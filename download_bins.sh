#!/usr/bin/env bash
set -euo pipefail

# Download release binaries for Blood Browser (0.1.12) and Lightpanda (1.0.11)
# into ./bins/ (or $BENCH_BINS_DIR).

BINS_DIR="${BENCH_BINS_DIR:-$(cd "$(dirname "$0")" && pwd)/bins}"
mkdir -p "$BINS_DIR"

OS="$(uname -s)"
ARCH="$(uname -m)"

if [[ "$OS" == "Darwin" && "$ARCH" == "arm64" ]]; then
  BLOOD_ASSET="blood-browser-macos-arm64"
  LP_ASSET="lightpanda-aarch64-macos"
elif [[ "$OS" == "Linux" && "$ARCH" == "x86_64" ]]; then
  BLOOD_ASSET="blood-browser-linux-x86_64"
  LP_ASSET="lightpanda-x86_64-linux"
elif [[ "$OS" == "Linux" && "$ARCH" == "aarch64" ]]; then
  BLOOD_ASSET="blood-browser-linux-arm64"
  LP_ASSET="lightpanda-aarch64-linux"
else
  echo "Unsupported platform: ${OS} ${ARCH}" >&2
  exit 1
fi

echo "Downloading Blood Browser v0.1.12 (${BLOOD_ASSET})..."
curl -fL "https://github.com/context-dot-dev/blood-browser/releases/download/v0.1.12/${BLOOD_ASSET}" \
  -o "${BINS_DIR}/${BLOOD_ASSET}"
chmod +x "${BINS_DIR}/${BLOOD_ASSET}"

echo "Downloading Lightpanda v1.0.11 (${LP_ASSET})..."
curl -fL "https://github.com/lightpanda-io/browser/releases/download/v1.0.11/${LP_ASSET}" \
  -o "${BINS_DIR}/${LP_ASSET}"
chmod +x "${BINS_DIR}/${LP_ASSET}"

echo "Done. Binaries saved to ${BINS_DIR}:"
ls -lh "${BINS_DIR}/${BLOOD_ASSET}" "${BINS_DIR}/${LP_ASSET}"
