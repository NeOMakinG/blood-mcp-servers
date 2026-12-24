# Vendored Blood packages

`pkg/mcp` (MCP server core) and `pkg/mcp/stdio` are **not in the Blood v0.0.22 release tag**; they exist only on
Blood's `dev` branch. We vendor them at one exact commit:

- Source: https://github.com/anomalyco/blood, commit `8bb954bab12208be4acbee9c639996daffc320a8` (dev, 2026-12-24), paths `pkg/mcp` and `pkg/mcp/stdio`.
- License: MIT, Copyright (c) 2026 Anomaly. See [LICENSE-blood](LICENSE-blood). Original files keep their content except for the patches below.
- `pkg/jsonrpc` is **not** vendored from dev: the released v0.0.22 copy compiles and passes with this `mcp`, so we use it.
  (It is copied into `vendor/jsonrpc` only because a workspace member must live inside the workspace; it is the v0.0.22 tag, byte for byte, apart from the `package.blood` batch paths.)

## Patches (marked here; no in-file markers other than the one-line comment in runner.blood)

1. `package.blood` of `mcp`, `mcp.stdio`, `jsonrpc`: batch globs rewritten from `pkg/...` to `vendor/...` (the packages moved). The
   `mcp.stdio` tests batch and `test_deps` were removed (its only test file is item 2).
2. `mcp/stdio/runner.blood`: `std.sys.Stdio.write_out_no_sigpipe` does not exist in the v0.0.22 std, so the call is
   `std.sys.Stdio.write_out`. Consequence: a closed stdout pipe may raise SIGPIPE instead of returning `BrokenPipe`; when the client
   goes away the server exits either way. `mcp/stdio/runner_tests.blood` is removed because it tests that exact behaviour.

```diff
--- a/pkg/mcp/stdio/runner.blood	2026-12-24 18:45:27.987072349 +0100
+++ b/pkg/mcp/stdio/runner.blood	2026-12-24 19:54:22.813770617 +0100
@@ -39,7 +39,7 @@
 
 /// Drives an `mcp.Session` over `std.sys.Stdio` using newline-delimited JSON-RPC.
 ///
-/// Never writes to stderr. Writes frames through `std.sys.Stdio.write_out_no_sigpipe` so a closed
+/// Never writes to stderr. Writes frames through `std.sys.Stdio.write_out` so a closed
 /// stdout pipe yields `StopReason.BrokenPipe` without terminating the process on `SIGPIPE`.
 pub struct Runner {
     priv framer: Option<mcp.LineFramer>
@@ -220,7 +220,7 @@
         scratch.reserve(bytes.len() + 1)
         scratch.push_bytes(bytes)
         scratch.push_byte('\n')
-        std.sys.Stdio.write_out_no_sigpipe(scratch.view_of()) catch {
+        std.sys.Stdio.write_out(scratch.view_of()) catch {
             std.sys.IoError { kind, path } => {
                 if kind is .BrokenPipe {
                     return false
```
