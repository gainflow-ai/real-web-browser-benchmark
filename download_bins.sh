#!/usr/bin/env bash
set -euo pipefail

# Download the pinned release binaries of Blood Browser 0.1.12, Lightpanda 1.0.11,
# Moli 1.1.38, and Obscura 0.3.0 into ./bins/ (or $BENCH_BINS_DIR) and verify SHA256.
# Kitesurf 2026.12.7 runs from Docker: ghcr.io/cloudflare/kitesurf:2026.12.7.

BINS_DIR="${BENCH_BINS_DIR:-$(cd "$(dirname "$0")" && pwd)/bins}"
mkdir -p "$BINS_DIR"

case "$(uname -s) $(uname -m)" in
  "Darwin arm64")
    BLOOD=blood-browser-macos-arm64
    BLOOD_SHA=e8fdd3185fa9eb95e19add2e6353cba49a078b5eebcf002f58f352f638d185bd
    LP=lightpanda-aarch64-macos
    LP_SHA=0abcfce928daa82d7ff7235351abc5b3f4fe906f5ce7a87d3765cced1e01ca53
    MOLI=moli-aarch64-apple-darwin.tar.gz
    MOLI_SHA=6d7d1a95efbfb63220c10bbb376fe41dea48ff77d75d416b5efe8d79dc7e0289
    OBSCURA=obscura-aarch64-macos.tar.gz
    OBSCURA_SHA=74a613f48712f0d2668599d71819db5087e86e23617b4f4c4fbb498d71d606c8 ;;
  "Linux x86_64")
    BLOOD=blood-browser-linux-x64
    BLOOD_SHA=8671c280575f8b568869f02c2dc51c84338bcbe4a8cd6ff359641ea9d3a6fd2c
    LP=lightpanda-x86_64-linux
    LP_SHA=8734662871929c56651670a4ce382d5a08e8aa701db5cff333fff8296a1ec120
    MOLI=moli-x86_64-unknown-linux-gnu.tar.gz
    MOLI_SHA=07c42bbd7c505fdd044de979e8911d341c1732ecd32468a849d671b205780f02
    OBSCURA=obscura-x86_64-linux.tar.gz
    OBSCURA_SHA=ec768f4ebe0148c32985e62114397a86974691e9f0364d14b24057aab4df1bdd ;;
  "Linux aarch64")
    BLOOD=blood-browser-linux-arm64
    BLOOD_SHA=8280d911ca4b123d770bdae730066028b949377da358ce9e8a40d217397af449
    LP=lightpanda-aarch64-linux
    LP_SHA=8b0f4797f8a9f90bcfa8e76b7bf05603395df282cd9fd171df0d522a792de43e
    MOLI=moli-aarch64-unknown-linux-gnu.tar.gz
    MOLI_SHA=8505016e8e73765f03b2e0acedc791b3f1e696958ad187341712e93ed769d24e
    OBSCURA=obscura-aarch64-linux.tar.gz
    OBSCURA_SHA=36175040350220dcb4b73624b5b056aa975b6fcb4a455f1e58ace0bcf7366082 ;;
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

curl -fL --retry 3 -o "$MOLI" \
  "https://github.com/lexmount/moli/releases/download/v1.1.38/$MOLI"
check "$MOLI" "$MOLI_SHA"
rm -rf _tmp_moli && mkdir -p _tmp_moli
tar -xzf "$MOLI" -C _tmp_moli
cp "$(find _tmp_moli -type f -name moli | head -n 1)" ./moli
rm -rf _tmp_moli "$MOLI"

curl -fL --retry 3 -o "$OBSCURA" \
  "https://github.com/h4ckf0r0day/obscura/releases/download/v0.3.0/$OBSCURA"
check "$OBSCURA" "$OBSCURA_SHA"
rm -rf _tmp_obscura && mkdir -p _tmp_obscura
tar -xzf "$OBSCURA" -C _tmp_obscura
cp "$(find _tmp_obscura -type f -name obscura | head -n 1)" ./obscura
WORKER_BIN="$(find _tmp_obscura -type f -name obscura-worker | head -n 1 || true)"
if [ -n "$WORKER_BIN" ]; then
  cp "$WORKER_BIN" ./obscura-worker
  chmod +x ./obscura-worker
fi
rm -rf _tmp_obscura "$OBSCURA"

chmod +x "$BLOOD" "$LP" ./moli ./obscura
ls -lh "$BLOOD" "$LP" ./moli ./obscura
