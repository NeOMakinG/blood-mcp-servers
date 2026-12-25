# Installing a prebuilt binary

Prebuilt binaries (Linux x86-64, macOS arm64) will be attached to the v0.1.0 release together with `.sha256` files. Replace `VERSION` below with the release tag, including the `v`. Verify the checksum, unpack (the archive holds a `bmcp-VERSION-PLATFORM/` directory), and point your MCP client at the `bmcp` file inside it with the argument `git` or `fetch` (`bmcp git`, `bmcp fetch`; fetch also needs curl 7.81 or newer, see below).

## CPU and OS requirements
Blood targets Linux x86-64-v3 (AVX2; Intel Haswell or AMD Excavator and newer) and macOS 15 or newer on Apple silicon; the binaries inherit this. On an older x86-64 CPU the Linux binary will not run (not tested on such a CPU).

## For `bmcp fetch`: curl and certificates
`bmcp fetch` runs the system `curl`, version 7.81 or newer, and refuses an older one with a message. Minimal container images often have no curl (`apt-get install curl`) and no certificate store (`apt-get install ca-certificates`): without curl the tool answers "curl is not installed", without certificates an https page answers "TLS certificate or handshake verification failed". Checked on clean Debian 12 and Ubuntu 22.04 containers and on macOS 15, whose curl needs nothing more.

## Linux
The release binary is built on Ubuntu 22.04 with Clang 18 and the release workflow fails if it needs a glibc symbol newer than 2.34 or the glibc 2.36 `DT_RELR` feature. That covers Debian 12, Ubuntu 22.04 and later, and RHEL 9 by version number; Debian 12 and Ubuntu 22.04 are exercised (Debian 12 by a container run of the protocol suite, Ubuntu 22.04 by CI), RHEL 9 is not in CI (the protocol suite passed once on AlmaLinux 9, a RHEL 9 rebuild). A binary you build yourself on a newer distribution may need a newer glibc: a build with the distribution's own recent Clang here failed to start on Ubuntu 22.04 (`GLIBC_ABI_DT_RELR` not found). `git` must be on PATH.

## macOS: quarantine and notarisation
The binary is ad-hoc signed by the Blood toolchain but **not notarised**. A file downloaded with a browser normally carries the `com.apple.quarantine` attribute. With that attribute set by hand on macOS 26 (not an actual browser download), `spctl` reports `rejected` and starting the binary from an SSH session hung without output until the attribute was removed.

Either remove the attribute after checking the checksum:
```sh
shasum -a 256 -c 'bmcp-VERSION-macos-arm64.tar.gz.sha256' \
  && tar -xzf 'bmcp-VERSION-macos-arm64.tar.gz' \
  && { xattr -d com.apple.quarantine 'bmcp-VERSION-macos-arm64/bmcp' 2>/dev/null || true; }   # attribute only present after a browser download
```
or download with `curl -LO`, which does not set the attribute.
