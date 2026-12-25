# Security

## Prompt injection (read this)
Everything these servers return is **data from outside your trust boundary**: commit messages, diffs, file names, and
fetched web pages can contain text written to look like instructions to your model. A server cannot fix that.
Do not give the model write or network tools in the same session that reads untrusted repositories or pages, without a
human confirming those actions.

## git
Threat: an untrusted repository (cloned from the internet) whose `.git/config`, `.gitattributes`, hooks, submodules or partial-clone
settings try to run code, or whose layout tries to make `--repository` read another repository.

Execution hardening (`bmcp/src/gitrun.blood`):
- Every git child runs with a scrubbed environment (nothing inherited, `HOME=/nonexistent`, global and system config off,
  `GIT_NO_LAZY_FETCH=1`, `GIT_ALLOW_PROTOCOL=none`).
- Overrides are passed as `GIT_CONFIG_COUNT/KEY_n/VALUE_n`, which outrank repository config and need no quoting (a filter named
  `a=b` cannot confuse them). They cover fsmonitor, hooks path, pagers, ssh, askpass, credential helpers, `diff.external`, all
  protocols (including `file`), every `gpg.*.program`, `format.pretty`, `branch.sort`, `tag.sort`, submodule recursion and more.
- The repository's own config is listed (`git config --list -z`, which executes nothing) and every `filter.*.clean|smudge|process`,
  `diff.*.command|textconv` and `pager.*` key is blanked, `hook.*.command` blanked, path-valued keys (`core.attributesFile`, `core.excludesFile`, `diff.orderFile`, `blame.ignoreRevsFile`, `mailmap.file`) pointed at `/dev/null`, git's own error text withheld under `--repository` (it can quote files named by config), and `filter.*.required` forced false. Under `--repository`, repositories using `include`/`includeIf` config directives are refused (an include could read config from outside the roots). **If the listing fails, exceeds
  1 MiB, or contains a key that is not valid UTF-8, the call is refused** rather than run unprotected.
- `--no-ext-diff --no-textconv --no-mailmap --no-color` on diff-producing commands; submodule *content* changes are ignored (`--ignore-submodules=dirty`, and `all` for status and working-tree diffs under `--repository`),
  explicit `--pretty`/`--format`/`--sort`.
- Revisions, targets, timestamps and branch filters must not start with `-` or contain NUL/CR/LF; targets and revisions follow
  `--end-of-options`; timestamps and `contains` filters are bound to their option (`--since=...`) or follow a fixed flag.
- Output is capped at 1 MiB (with a notice, git is killed) and each git process gets 30 s (a call runs three git processes, `git_diff` up to nine for a range, plus `realpath` and two or three `find` scans under `--repository`, so a worst-case call can take minutes).

Note: git must open a repository's config to answer the first path query, so an `include` target may be *parsed* (not exposed) before the refusal; an outside file that parses as config makes the response say "include directives", a non-config file does not, which reveals only that kind of fact.

### What `--repository` is, and is not

`--repository` restricts **which repositories a client may name**. A request is resolved with `realpath` and must lie inside an
allowed root **before git looks at it** (probing cannot tell repositories from other directories outside the roots), and its work
tree, git directory and common directory must each lie in some allowed root. We also refuse, under `--repository`, repositories
with object alternates, symbolic links inside the git directory, a nested `.git` in the work tree (submodules, nested or planted
repositories), `include`/`includeIf` config directives, and ref storage other than `files`; git's own error text is withheld and
path-valued config keys are neutralised. This closes `..`, symlink, `core.worktree`, `gitdir:`-file, alternates, submodule and
mailmap tricks that were found and tested.

**It is not a sandbox.** Git has many ways in which the *contents* of a hostile repository can make git read other files that the
server's user can read: for example a crafted `.git/index` with `../` or absolute entry paths, a work-tree directory symlinked
elsewhere combined with matching index stat data, or a `multi-pack-index` naming pack files elsewhere. Review rounds found several of
these, we closed the ones that are cheap and testable (`core.multiPackIndex` is forced off, nested `.git` and reftable are refused),
and we do **not** claim to have closed the class. If the repositories inside your allowed roots are untrusted, run `bmcp` inside an
OS sandbox that exposes only those roots (Landlock, bubblewrap, a container, macOS `sandbox-exec`). Code execution from a hostile
repository is a separate property and is covered by the tests listed above.

Tests: `tests/git_security.py`. Residual risks: (0) hostile repository contents reading other files (see "It is not a sandbox"); (1) a check-then-use race: the path is validated, then git runs against the validated `--git-dir`/`--work-tree` (pinned), but a directory on that path could still be swapped for a symlink in between by a concurrent local attacker;
(so the window is small but not zero);
(2) a git bug, or a code-executing config key we do not know; (3) repositories that rely on required clean filters (for example Git LFS)
are shown without the filter applied.

## fetch
`bmcp fetch` downloads pages a model asks for. Its network policy (strict URL parser, public addresses only, address pinning, manual redirects, fixed curl arguments, size and time limits, certificate checking) and its tests are described in [fetch.md](fetch.md). Remaining risks: prompt injection from page text; `curl` and the system certificate store are trusted; `--allow-private-ips` and `--allow-address` remove protection on purpose; a page can make the server spend up to the time limit (`timeout_ms`, 30 s default, one transfer budget shared by robots.txt, every redirect hop and the download; DNS lookups and conversion are not counted) and, for a 10 MiB page, typically about 130 MB and up to about 260 MB of memory per call (informal observations from review runs, not a ceiling and not reproducible from this repo; worst of the hostile 10 MiB pages we tried: nested quotes around many code blocks, long `id`/`role` values, a million paragraphs, 400,000 table rows; other shapes may cost more); DNS answers come from the system resolver (a hostile resolver can only return addresses that must pass the same policy).
