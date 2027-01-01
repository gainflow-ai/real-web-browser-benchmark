#!/usr/bin/env bash
set -euo pipefail

# Download the pinned release binaries of Blood Browser 0.1.14, Lightpanda 1.0.12,
# Moli 1.1.39, and Obscura 0.3.0 into ./bins/ (or $BENCH_BINS_DIR) and verify SHA256.
# Kitesurf 2026.12.7 runs from Docker: ghcr.io/cloudflare/kitesurf:2026.12.7.

BINS_DIR="${BENCH_BINS_DIR:-$(cd "$(dirname "$0")" && pwd)/bins}"
mkdir -p "$BINS_DIR"

case "$(uname -s) $(uname -m)" in
  "Darwin arm64")
    BLOOD=blood-browser-macos-arm64
    BLOOD_SHA=3b7034b0e16f6c9f7e8e8435f79a1896b282276b3d7fa11f0331a3e1addcfe70
    LP=lightpanda-aarch64-macos
    LP_SHA=4d7687c0ef47dc4e3c14dec19c205551056e89fdd947908d7e1445c4c3f409ec
    MOLI=moli-aarch64-apple-darwin.tar.gz
    MOLI_SHA=51dae7eced56add585af8c056478d06614ed40d6ab9d336de724ec71263b6ad4
    OBSCURA=obscura-aarch64-macos.tar.gz
    OBSCURA_SHA=74a613f48712f0d2668599d71819db5087e86e23617b4f4c4fbb498d71d606c8 ;;
  "Linux x86_64")
    BLOOD=blood-browser-linux-x64
    BLOOD_SHA=415e7da0b603b87ada0b6d73ee000b3125f3924b2be27360ba12cc6a5bdd13cd
    LP=lightpanda-x86_64-linux
    LP_SHA=a7b96c2317f02e88c268587a1907834b88dcb89705d402bdd8928620202cb060
    MOLI=moli-x86_64-unknown-linux-gnu.tar.gz
    MOLI_SHA=3a19585c06b78500e67596b8ed3b81641347e33a4a13286c149c2d300c8795b3
    OBSCURA=obscura-x86_64-linux.tar.gz
    OBSCURA_SHA=ec768f4ebe0148c32985e62114397a86974691e9f0364d14b24057aab4df1bdd ;;
  "Linux aarch64")
    BLOOD=blood-browser-linux-arm64
    BLOOD_SHA=f3b0df5dc4b78b1e15170cfdef8dfdad90ca0632b6ed51c59e82dc6a634d992d
    LP=lightpanda-aarch64-linux
    LP_SHA=5f2032e915e9793f12a0c197d60e78853784061b4fd1913f0ea212ad4c07b274
    MOLI=moli-aarch64-unknown-linux-gnu.tar.gz
    MOLI_SHA=9ffcbc9ca4231b5d42af84deec0875626d57eb551432db663f1638a500757e20
    OBSCURA=obscura-aarch64-linux.tar.gz
    OBSCURA_SHA=36175040350220dcb4b73624b5b056aa975b6fcb4a455f1e58ace0bcf7366082 ;;
  *)
    echo "Unsupported platform: $(uname -s) $(uname -m)" >&2
    exit 1 ;;
esac

check() { echo "$2  $1" | shasum -a 256 -c -; }

cd "$BINS_DIR"

curl -fL --retry 3 -o "$BLOOD.gz" \
  "https://github.com/context-dot-dev/blood-browser/releases/download/v0.1.14/$BLOOD.gz"
check "$BLOOD.gz" "$BLOOD_SHA"
gunzip -f "$BLOOD.gz"

curl -fL --retry 3 -o "$LP" \
  "https://github.com/lightpanda-io/browser/releases/download/1.0.12/$LP"
check "$LP" "$LP_SHA"

curl -fL --retry 3 -o "$MOLI" \
  "https://github.com/lexmount/moli/releases/download/v1.1.39/$MOLI"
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
