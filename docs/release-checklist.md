# Before tagging v0.1.0
Done in the commit that is tagged (the tarballs contain README.md and CHANGELOG.md):
- README: replace "planned for the v0.1.0 release ... There is no release yet" with the real download text; decide whether "pre-alpha" still applies.
- CHANGELOG: "0.1.0 (not yet released)" becomes the release date.
- docs/install.md: "will be attached" becomes present tense.
- docs/release-notes-0.1.0.md is published as the release body (`release.yml`, `--notes-file`).
- main CI must be green on that commit on all three systems (tag pushes do not run `ci.yml`).
- The release workflow does not run the parity test; CI does.
- Clean-machine checks of the dry-run artifacts (2026-12-25, `release.yml` run by workflow_dispatch): Debian 12 and Ubuntu 22.04 containers (no curl, curl without certificates, curl with certificates) and macOS 15 arm64 (quarantine attribute set then cleared, signature present, fetch of a public page, no curl on PATH). Repeated on the artifacts after the GitHub file page fix: the Linux artifact in Debian 12 (no curl: clear message) and Ubuntu 22.04 (curl 7.81 without certificates: TLS message naming ca-certificates; with certificates: a GitHub source file page returns its code as one code block without line numbers); the macOS build of the same source on the macOS 15 mini (unit tests, 85 fetch checks, the same GitHub page, no curl on PATH), because the GitHub macOS runner stayed queued. Repeat once more on the release artifacts after tagging.
