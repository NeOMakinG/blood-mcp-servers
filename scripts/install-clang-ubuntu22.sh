#!/bin/sh
# Ubuntu 22.04 only ships Clang 13-15; Blood v0.0.22 needs Clang 16+. Install clang-18 from apt.llvm.org (jammy).
# Used by CI and the release build so the Linux binary links against glibc 2.35 and runs on Debian 12, Ubuntu 22.04+, RHEL 9.
set -eu
sudo install -d -m 0755 /etc/apt/keyrings
K=$(mktemp -d)
curl -fsSL -o "$K/key.asc" https://apt.llvm.org/llvm-snapshot.gpg.key
gpg --dearmor -o "$K/key.gpg" "$K/key.asc"
sudo install -m 0644 "$K/key.gpg" /etc/apt/keyrings/apt.llvm.org.gpg
rm -r "$K"
echo "deb [signed-by=/etc/apt/keyrings/apt.llvm.org.gpg] https://apt.llvm.org/jammy/ llvm-toolchain-jammy-18 main" | sudo tee /etc/apt/sources.list.d/llvm18.list >/dev/null
sudo apt-get update -qq
sudo apt-get install -y -qq clang-18 lld-18
if [ -n "${GITHUB_ENV:-}" ]; then echo "BLOOD_CC=/usr/bin/clang-18" >> "$GITHUB_ENV"; fi
clang-18 --version | head -1
