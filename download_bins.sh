#!/usr/bin/env bash
set -euo pipefail

# Download the release binaries of Blood Browser 0.1.12 and Lightpanda 1.0.11
# into ./bins/ (or $BENCH_BINS_DIR) and check them against the published SHA256.

BINS_DIR="${BENCH_BINS_DIR:-$(cd "$(dirname "$0")" && pwd)/bins}"
mkdir -p "$BINS_DIR"

case "$(uname -s) $(uname -m)" in
  "Darwin arm64")
    BLOOD=blood-browser-macos-arm64
    BLOOD_SHA=e8fdd3185fa9eb95e19add2e6353cba49a078b5eebcf002f58f352f638d185bd
    LP=lightpanda-aarch64-macos
    LP_SHA=0abcfce928daa82d7ff7235351abc5b3f4fe906f5ce7a87d3765cced1e01ca53 ;;
  "Linux x86_64")
    BLOOD=blood-browser-linux-x64
    BLOOD_SHA=8671c280575f8b568869f02c2dc51c84338bcbe4a8cd6ff359641ea9d3a6fd2c
    LP=lightpanda-x86_64-linux
    LP_SHA=8734662871929c56651670a4ce382d5a08e8aa701db5cff333fff8296a1ec120 ;;
  "Linux aarch64")
    BLOOD=blood-browser-linux-arm64
    BLOOD_SHA=8280d911ca4b123d770bdae730066028b949377da358ce9e8a40d217397af449
    LP=lightpanda-aarch64-linux
    LP_SHA=8b0f4797f8a9f90bcfa8e76b7bf05603395df282cd9fd171df0d522a792de43e ;;
  *)
    echo "Unsupported platform: $(uname -s) $(uname -m)" >&2
    exit 1 ;;
esac

check() { echo "$2  $1" | shasum -a 256 -c -; }

cd "$BINS_DIR"
curl -fL --retry 3 -o "$BLOOD.gz" \
  "https://github.com/context-dot-dev/blood-browser/releases/download/v0.1.12/$BLOOD.gz"
check "$BLOOD.gz" "$BLOOD_SHA"
gunzip -f "$BLOOD.gz"

curl -fL --retry 3 -o "$LP" \
  "https://github.com/lightpanda-io/browser/releases/download/1.0.11/$LP"
check "$LP" "$LP_SHA"

chmod +x "$BLOOD" "$LP"
ls -lh "$BLOOD" "$LP"
