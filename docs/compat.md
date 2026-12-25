# Compatibility with the official servers

## MCP revisions
`pkg/mcp` negotiates 2025-06-18, 2025-11-25 and 2026-07-28 (stateless, `server/discover`). `bmcp` adds nothing on top.
Real-client results (Claude Code, Codex, opencode, MCP Inspector) are in [clients.md](clients.md).

## fetch
See [fetch.md](fetch.md) for the list of differences from `mcp-server-fetch`.

## git (`bmcp git [--repository PATH]...`) vs `mcp-server-git` 2026.12.18
Same tool names and arguments for: `git_status`, `git_diff_unstaged`, `git_diff_staged`, `git_diff`, `git_log`,
`git_show`, `git_branch`. Output is identical, ignoring trailing newlines, on the repositories in `tests/parity_git.py` (linear history; merge, upstream ahead, UTC dates, remote branches, detached HEAD), except for the differences below. This list is the known set, not a proof of completeness.

| Difference | Detail |
|---|---|
| **No write tools** | `git_add`, `git_commit`, `git_reset`, `git_create_branch`, `git_checkout`, `git_merge` are absent. A client that calls them gets "Unknown tool". |
| `git_remote`, `git_diff_summary` | Not implemented in v0.1. |
| Global ignore | The user's global git config is ignored, so `core.excludesFile` / `~/.config/git/ignore` entries (such as `.DS_Store`) are not applied: those files show as untracked. |
| `git_show` (more) | Merges print a `Merge:` line; mode changes and renames add `old mode`/`new mode`/`similarity`/`rename` lines; pure renames, mode-only changes and binary files lack the official `---`/`+++` lines, so for those the output is not a superset. `A..B` is accepted as a revision. |
| `git_show` (headers) | Keeps the `diff --git`, `index` and `new/deleted file mode` lines the official server drops; for ordinary content changes this makes ours a superset. Merges show the first-parent diff like the official server. See the row above for the cases that are not a superset. |
| Submodules | Submodule *content* changes are not reported (`--ignore-submodules=dirty`); a changed submodule pointer is, except in `git_status` and working-tree diffs under `--repository` (see below). |
| `git_branch` | Names only, as the official server prints today (`remote` lists `origin/main`; `all` lists `remotes/origin/main`, like the official server); a detached HEAD line is omitted. |
| `git_show` on a merge | First-parent diff, like the official server. On an annotated tag the tag header is shown in addition to the commit. |
| `git_status` | Upstream tracking lines match the official output. |
| Hooks symlinked into `.git` | Under `--repository`, a repository whose git directory contains any symbolic link (for example a symlinked hook) is refused. |
| CLI | `-r PATH`, `--repository=PATH` and `-v` are accepted like the official CLI. |
| Config | The user's global and system git config is **ignored** (`GIT_CONFIG_GLOBAL=/dev/null`), so e.g. a global `safe.directory` does not apply, and display or advice settings in it (`advice.statusHints`, `status.short`, `diff.noprefix`, `core.abbrev`) do not change our output while the official server follows them. `tests/parity_git.py` therefore runs both servers with user and system git config neutralised. Repos owned by another user are refused by git. |
| Errors | A bad ref or option-looking value is an `isError` tool result with our own message, not GitPython's. |
| Optional-field validation | We do not reject unknown extra arguments. |
| `--repository` | Resolved with `realpath` plus git's own view of the work tree, git dir and common dir (see docs/security.md). Several `--repository` flags are allowed (the official takes one). |
| Large output | Output over 1 MiB is truncated with a notice (the official server returns everything). |
| Required filters | Repos using `filter.*.required` (Git LFS) are shown unfiltered. |
| Bare repositories | Refused ("not a valid Git repository"); the official server serves `git_log` and `git_branch` on them. |
| `git_show` on a tree or tag | A tree adds a `tree <rev>` header; an annotated tag adds the tag header. |
| `git_log` | `max_count=0` returns an empty success (official: error); a date range with no matches returns an empty history (official: "No commits match" message). |
| Repository config | Display settings (`status.showUntrackedFiles`, `status.short`, `status.branch`, `diff.noprefix`, `diff.srcPrefix`, `diff.dstPrefix`, `diff.mnemonicPrefix`, `color.*`) and path-valued keys (`core.excludesFile`, `core.attributesFile`, `diff.orderFile`, `mailmap.file`) in the repository's own config are overridden with git defaults; the official server honours them. Other display keys we did not list may still apply. |
| Subdirectory `repo_path` | Accepted (resolved to the repository root); the official server rejects it. |
| `--repository` and submodules | A repository whose work tree contains a nested `.git` (initialised submodule, nested repository) is refused. Status does not report submodule changes (a notice is appended to `git_status`). |
| `--repository` and `include` | A repository whose config has `include.*`/`includeIf.*` directives is refused. |
| Index refresh | `git_diff_unstaged` may refresh `.git/index` stat data (git behaviour); no file content is changed. `readOnlyHint` means no content changes. |
| `git_show` / `git_log` text | Leading blank lines and trailing whitespace of messages are trimmed in `git_show`; a `+++ b/x y.txt` line for paths with spaces ends in a tab (git's own output; the official server drops it); commits declaring a non-UTF-8 encoding are shown re-encoded (better than the official server's replacement characters). |
| `--repository` and shared clones | Repositories with object alternates (`git clone --shared`, `--reference`) are refused. |
| `git_show` paths with a double quote | Git quotes the path in the `+++` line (`+++ "b/q\"t.txt"`); the official server prints it unquoted. |
| `git_diff` with blob endpoints | `HEAD~1:a.txt..HEAD:a.txt` prints blob ids as paths (endpoints are resolved first). |
| Argument validation | Explicit `null` for `max_count`/`context_lines` is accepted; targets like `^HEAD` are accepted by `git_diff` and give an empty result for `git_show` (the official server rejects them). |
| `--repository` and reftable | Repositories using the `reftable` ref backend are refused under `--repository` (a `tables.list` may name files elsewhere); served normally without it. |
| `--repository` pointing inside a repository | `--repository /repo/subdir` does not allow `repo_path=/repo` (the official server treats a path inside a repository as selecting the whole repository). Allow the repository root. |
| `--repository` and linked worktrees | Allowing only a linked worktree is refused (its git directory lives in the main repository); add a second `--repository` for the main repository. |
| Numeric arguments | `max_count`, `context_lines` must be JSON integers (or `null`); the official server also accepts numeric strings (`"3"`) and `3.0`. |
| MCP prompts and flags | The official `git_commit_message` / `git_summarize_changes` prompts are not provided (`prompts/list` returns method-not-found). `-v`, `-vv` and `--verbose` are accepted and ignored; `--transport` and other flags are not supported and make `bmcp` exit with a usage error. |
| `git_show` tabs | Tabs inside commit messages are expanded to spaces (`--pretty=medium`); the official server keeps them. `git_log` is unaffected. |
| `git_diff` with target `..` or `...` | Accepted and resolves both ends to `HEAD` (empty diff); the official server rejects it. |
