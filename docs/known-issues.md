# Known issues and workarounds

Blood takes no outside issues or PRs, so workarounds live here.

| # | Issue | Workaround |
|---|---|---|
| 1 | `pkg/mcp` is not in the Blood v0.0.22 tag. | Vendored at a pinned dev commit, see `vendor/README.md`. |
| 2 | `std.sys.Stdio.write_out_no_sigpipe` (used by dev `mcp.stdio`) is missing in v0.0.22 std. | One-line patch to `write_out`; a closed stdout pipe can end the process with SIGPIPE, which is what we want anyway when the client is gone. |
| 3 | `gh repo create --source .` fails from a git worktree ("not a git repository"). | Create the repo, then `git remote add` and push. |
| 4 | `std.os.args()` has no program name at index 0. | Subcommand is `args[0]`. |
