# Before tagging v0.1.0
Done in the commit that is tagged (the tarballs contain README.md and CHANGELOG.md):
- README: replace "planned for the v0.1.0 release ... There is no release yet" with the real download text; decide whether "pre-alpha" still applies.
- CHANGELOG: "0.1.0 (not yet released)" becomes the release date.
- docs/install.md: "will be attached" becomes present tense.
- docs/release-notes-0.1.0.md is published as the release body (`release.yml`, `--notes-file`).
- main CI must be green on that commit on all three systems (tag pushes do not run `ci.yml`).
- The release workflow does not run the parity test; CI does.
- Clean-machine checks of the dry-run artifacts (2026-12-25, `release.yml` run by workflow_dispatch): Debian 12 and Ubuntu 22.04 containers (no curl, curl without certificates, curl with certificates) and macOS 15 arm64 (quarantine attribute set then cleared, signature present, fetch of a public page, no curl on PATH). Repeat on the final artifacts after the last code change.
