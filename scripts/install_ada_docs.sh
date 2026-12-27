#!/usr/bin/env bash
# Copyright 2026 Intelligent Robotics Lab
set -euo pipefail

# Install the matching Alire toolchain and GNATdoc for Linux x86-64.
destination=$(realpath -m "${1:?Pass an installation directory}")
mkdir -p "$destination"
downloads=$(mktemp -d)
trap 'rm -rf "$downloads"' EXIT

install_archive() {
    local release=$1 archive=$2 digest=$3
    curl --fail --silent --show-error --location --retry 3 \
        "https://github.com/alire-project/GNAT-FSF-builds/releases/download/$release/$archive.tar.gz" \
        --output "$downloads/$archive.tar.gz"
    printf '%s  %s\n' "$digest" "$downloads/$archive.tar.gz" | sha256sum --check --status
    tar -xzf "$downloads/$archive.tar.gz" -C "$destination"
}

install_archive gnat-15.3.0-1 gnat-x86_64-linux-15.3.0-1 \
    a6af58cbe96b8ed92b9d9929f89547c1be2ce96b86bb86422026074094429001
install_archive gnatdoc-26.0.0-1 gnatdoc-x86_64-linux-26.0.0-1 \
    a3a91ecf48c2eba1d6a8c0a98397f5ccc98482f7b9370f18b5e37f86dce1d96c

printf '%s\n' "$destination/gnat-x86_64-linux-15.3.0-1/bin" \
    "$destination/gnatdoc-x86_64-linux-26.0.0-1/bin"
