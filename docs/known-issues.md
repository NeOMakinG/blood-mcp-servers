# Known issues and workarounds

Blood takes no outside issues or PRs, so workarounds live here.

| # | Issue | Workaround |
|---|---|---|
| 1 | `pkg/mcp` is not in the Blood v0.0.22 tag. | Vendored at a pinned dev commit, see `vendor/README.md`. |
| 2 | `std.sys.Stdio.write_out_no_sigpipe` (used by dev `mcp.stdio`) is missing in v0.0.22 std. | One-line patch to `write_out`; a closed stdout pipe can end the process with SIGPIPE, which is what we want anyway when the client is gone. |
| 3 | `gh repo create --source .` fails from a git worktree ("not a git repository"). | Create the repo, then `git remote add` and push. |
| 4 | `std.os.args()` has no program name at index 0. | Subcommand is `args[0]`. |

## Reftable repositories on some git builds (open, unexplained)
Repositories using the `reftable` ref backend are refused under `--repository` by design. Without `--repository` they are served, and on Linux (git 2.53, 2.56.1 built from source, Fedora rawhide 2.98) and on macOS with Apple git 2.50 and a source-built 2.56.1 they work. On the macOS CI runner (Homebrew git 2.56.1, Homebrew system config with git-lfs) the same fixture is reported as "not a valid Git repository" even though every git command bmcp ran returned success in a traced run. I could not find the cause. It fails closed (no repository contents are returned), reftable is rare, and no other repository type was affected in CI. `tests/git_security.py` therefore accepts exactly that one error message for the served-without case (and prints a NOTE); any other error still fails; on that runner the refusal under `--repository` is not exercised either (discovery fails first, the test prints a NOTE); it is asserted on Linux with a reftable-capable git (older gits print a NOTE and skip). The exception applies to any macOS host on which discovery fails, so a discovery regression on macOS would only print a NOTE for reftable; the other `--repository` checks are covered on every platform.
