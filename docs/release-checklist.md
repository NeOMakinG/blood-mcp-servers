# Before tagging v0.1.0
Done in the commit that is tagged (the tarballs contain README.md and CHANGELOG.md):
- README: replace "planned for the v0.1.0 release ... There is no release yet" with the real download text; decide whether "pre-alpha" still applies.
- CHANGELOG: "0.1.0 (not yet released)" becomes the release date.
- docs/install.md: "will be attached" becomes present tense.
- docs/release-notes-0.1.0.md is published as the release body (`release.yml`, `--notes-file`).
- main CI must be green on that commit on all three systems (tag pushes do not run `ci.yml`).
- The release workflow does not run the parity test; CI does.
