#!/bin/sh
# Install the pinned Blood v0.0.22 toolchain into $HOME/.blood from the GitHub release, verifying sha256.
# Usage: scripts/install-blood.sh   (linux x86-64 or macos arm64)
set -eu
V=0.0.22
case "$(uname -s)-$(uname -m)" in
  Linux-x86_64) A=linux-x86_64; SUM=f2189452575967f00d754e8a9c67dc6a915f9d8e8110b65514dcf52547e20b7b ;;
  Darwin-arm64) A=macos-arm64;  SUM=c25990eff1787df0a1be04a66173f5f46c32d0c9c90766ec3b28a70d6f17d5c4 ;;
  *) echo "unsupported platform" >&2; exit 1 ;;
esac
D=$(mktemp -d)
trap 'rm -rf "$D"' EXIT
curl -fsSL -o "$D/b.tar.gz" "https://github.com/anomalyco/blood/releases/download/v$V/blood-$V-$A.tar.gz"
if command -v sha256sum >/dev/null; then GOT=$(sha256sum "$D/b.tar.gz" | cut -d' ' -f1); else GOT=$(shasum -a 256 "$D/b.tar.gz" | cut -d' ' -f1); fi
[ "$GOT" = "$SUM" ] || { echo "checksum mismatch: $GOT" >&2; exit 1; }
T="$HOME/.blood/toolchains/v$V"
mkdir -p "$T" "$HOME/.blood/bin"
tar -xzf "$D/b.tar.gz" -C "$T"
ln -sfn "toolchains/v$V" "$HOME/.blood/default"
ln -sfn ../default/blood "$HOME/.blood/bin/blood"
"$HOME/.blood/bin/blood" --version
