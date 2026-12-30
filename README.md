# Real-Web Headless Browser Benchmark

Eight ways to read a web page, measured on **30 live public pages**: three rounds per page (720 page runs), two 30-step memory suites, and a 4x concurrency suite.

- **Plain HTTP (`curl_cffi` 0.17.0)**: no browser at all.
- **Lightpanda 1.0.11**: headless browser in Zig with V8, driven over Playwright CDP.
- **Chrome Headless Shell (`chromium_headless_shell-1255`)**: the Chromium reference, driven by Playwright.
- **Blood Browser 0.1.12**: headless browser written in Blood with its own JavaScript engine, driven over Playwright CDP.
- **Moli 1.1.38**: headless browser in Rust with V8 and on-demand layout, driven over Playwright CDP.
- **Camoufox 0.5.11**: headless browser based on Firefox.
- **Obscura 0.3.0**: headless browser in Rust with V8 and a native rendering engine, driven over Playwright CDP.
- **Cloudflare Kitesurf 2026.12.7 (Docker)**: Cloudflare's Rust/WASM headless browser running in its official `workerd` container (`ghcr.io/cloudflare/kitesurf:2026.12.7`), driven over Playwright CDP.

By [Gainflow](https://gainflow.ai). Every script and raw result is here. One of the 30 pages is our own pricing page.

Earlier 5-engine writeup with interactive charts: [gainflow.ai/blog/headless-browser-benchmark-real-web](https://gainflow.ai/blog/headless-browser-benchmark-real-web)

## Key findings (30 December 2026, Linux x86_64)

1. **23 of our 30 pages did not need a headless browser.** Plain HTTP was 2.7x faster than Chrome on those pages at 74 MiB RSS. We picked the corpus, so this is not a share of the whole web; the same 23 pages passed on Linux and macOS.
2. **Lightpanda 1.0.11** was the fastest and lightest browser across all three suites: 30/30 pages (90/90 runs), 1.3x faster than Chrome on the same 23 pages, 133 MiB peak PSS in Suite 1, 54 MiB after 30 fresh sessions, and 2.7x less RAM than Chrome at 4x concurrency.
3. **Moli 1.1.38** was the only Rust alternative to pass **30/30 (90/90)** and **12/12** under 4x concurrency with native multi-context CDP (`browser.new_context()`), matching Chrome's 4x throughput (8.41 s vs 8.61 s) at half the memory (304 MiB vs 625 MiB PSS).
4. **Cloudflare Kitesurf 2026.12.7 (self-hosted Docker)** used more RAM than Chrome Headless Shell in every suite (730 MiB peak PSS in Suite 1, 539–593 MiB after 30 pages, 802 MiB at 4x concurrency) and ran 2.6x slower than Chrome on the same 23 pages. It failed `crates.io/crates/tokio` in all runs.

Median time on the same 23 pages (every page plain HTTP passed), without the scripted wait after `load`:

| Engine | Same 23 pages | Against Chrome |
| --- | ---: | ---: |
| **Plain HTTP (`curl_cffi`)** | 156 ms | 2.7x faster |
| **Lightpanda 1.0.11** | 312 ms | 1.3x faster |
| **Chrome Headless Shell** | 418 ms | reference |
| **Blood Browser 0.1.12** | 461 ms | 1.1x slower |
| **Moli 1.1.38** | 625 ms | 1.5x slower |
| **Camoufox 0.5.11** | 743 ms | 1.8x slower |
| **Obscura 0.3.0** | 760 ms | 1.8x slower |
| **Cloudflare Kitesurf 2026.12.7** | 1.08 s | 2.6x slower |

![Suite 1: 8 engines on 30 live pages across 3 rounds](charts/suite1-speed-and-pass.png)

Machine: AMD EPYC 9V45 96-Core Processor, 4 cores, 15.6 GiB RAM, Ubuntu 24.04 ([workflow](.github/workflows/linux.yml), full run [`linux-results-52739833947`](https://github.com/gainflow-ai/real-web-browser-benchmark/tree/linux-results-52739833947)). Memory is PSS of the full browser process tree (the host PID of `workerd` for Kitesurf's container), which counts shared pages once. Plain HTTP is a single process, so its figure is RSS.

### Suite 1: 30 pages x 3 rounds (90 runs per engine, 720 total)

Every round starts a fresh browser. Every page has a 15 s timeout, waits for `load`, then waits the same fixed settle time in every browser (0 ms on static docs, 500 ms on SSR pages, 2,000 ms on CSR SPAs). All HTML goes through one open-source extractor (`selectolax` and `html-to-markdown`).

| Engine | Pages passed (2 of 3 rounds) | Runs passed | Static · SSR · CSR | p50 (with wait) | p95 (with wait) | Peak memory |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| **Plain HTTP (`curl_cffi`)** | 23 / 30 | 69 / 90 | 10/10 · 12/12 · 1/8 | 156 ms | 230 ms | 74 MiB |
| **Lightpanda 1.0.11** | 30 / 30 | 90 / 90 | 10/10 · 12/12 · 8/8 | 824 ms | 2.60 s | 133 MiB |
| **Chrome Headless Shell** | 30 / 30 | 90 / 90 | 10/10 · 12/12 · 8/8 | 953 ms | 4.78 s | 481 MiB |
| **Blood Browser 0.1.12** | 29 / 30 | 88 / 90 | 10/10 · 11/12 · 8/8 | 1.11 s | 5.23 s | 428 MiB |
| **Moli 1.1.38** | 30 / 30 | 90 / 90 | 10/10 · 12/12 · 8/8 | 1.18 s | 4.77 s | 248 MiB |
| **Camoufox 0.5.11** | 30 / 30 | 90 / 90 | 10/10 · 12/12 · 8/8 | 1.29 s | 5.19 s | 1,271 MiB |
| **Obscura 0.3.0** | 29 / 30 | 86 / 90 | 10/10 · 11/12 · 8/8 | 1.57 s | 5.38 s | 312 MiB |
| **Cloudflare Kitesurf 2026.12.7** | 29 / 30 | 77 / 90\* | 10/10 · 12/12 · 7/8 | 1.55 s | 4.19 s | 730 MiB |

- `p50 (with wait)` and `p95 (with wait)` include the scripted post-load settle time, which plain HTTP does not have, and for HTTP cover only the 23 passing pages. Compare raw speed with the Same 23 table above.
- **Plain HTTP** passed all 10 static docs, all 12 SSR pages, and 1 of 8 CSR SPAs (`angular.dev/overview`).
- **Lightpanda, Chrome, Moli, and Camoufox** passed 30/30 pages and 90/90 runs with 0 errors.
- **Blood Browser** rendered all 8 CSR SPAs; both failed runs were 15 s timeouts on `blood-lang.org`.
- **Obscura** missed pricing assertions (`pro`, `$25`) on `supabase.com/pricing` in all 3 rounds and hit one 15 s timeout on `vuejs.org/guide/introduction.html` in round 3.
- **\*Cloudflare Kitesurf (Docker)** deterministically missed `crates.io/crates/tokio` (CSR Ember SPA: returned 62 words without the crate body). In round 2 of the main run (`52739833947`), the container stalled on `stripe.com/pricing` and dropped its default context, causing 10 cascading `IndexError` errors before our harness restarted on an empty `browser.contexts` list. In a follow-up Suite 1 verification run with automatic restart enabled ([`linux-results-52750303876`](https://github.com/gainflow-ai/real-web-browser-benchmark/tree/linux-results-52750303876)), Kitesurf recovered from 1 `stripe.com/pricing` restart and passed **87 / 90 runs (29 / 30 pages)**, failing only `crates.io/crates/tokio` (3/3), with the same speed ratio against Chrome (`2.57x` vs `2.59x` in the main run) and `736 MiB` peak PSS.
- Median word recall against Chrome was **1.000** for every browser (`0.999` for plain HTTP) on the pages it passed.

### Suites 2A and 2B: memory over 30 page loads

Six live pages (`books.toscrape.com`, `quotes.toscrape.com/js/`, `gainflow.ai/pricing`, `react.dev/learn`, `todomvc.com/examples/react/dist/`, `blood-lang.org`) opened in turn, five times. Three runs per browser; the table and chart show the run with the middle peak PSS.

![Suites 2A and 2B: one tab and a fresh context per page across 7 browsers](charts/ram-growth-30-steps.png)

| Engine | 2A: one tab (loads passed, idle to step 30, peak) | 2B: fresh context / CDP session per page |
| --- | --- | --- |
| **Lightpanda 1.0.11** | 30 / 30, 19 to 115 MiB (peak 129 MiB) | 30 / 30, 15 to 54 MiB (peak 55 MiB) |
| **Moli 1.1.38** | 30 / 30, 64 to 296 MiB (peak 309 MiB) | 30 / 30, 64 to 114 MiB (peak 178 MiB) |
| **Obscura 0.3.0** | 30 / 30, 32 to 233 MiB (peak 233 MiB) | 30 / 30, 32 to 179 MiB (peak 179 MiB)\* |
| **Blood Browser 0.1.12** | 20 / 30, 15 to 133 MiB (peak 133 MiB) | 26 / 30, 15 to 98 MiB (peak 98 MiB) |
| **Chrome Headless Shell** | 30 / 30, 122 to 353 MiB (peak 412 MiB) | 30 / 30, 123 to 224 MiB (peak 234 MiB) |
| **Cloudflare Kitesurf 2026.12.7** | 30 / 30, 360 to 593 MiB (peak 662 MiB) | 30 / 30, 359 to 539 MiB (peak 604 MiB) |
| **Camoufox 0.5.11** | 30 / 30, 170 to 995 MiB (peak 1,283 MiB) | 30 / 30, 171 to 908 MiB (peak 1,191 MiB) |

- Because Lightpanda and Kitesurf expose a single context per connection/browser, Suite 2B opens a fresh CDP connection per page (creating a new context on Lightpanda, and opening/closing a fresh page + clearing cookies on Kitesurf's default context) while keeping the server process running.
- **Lightpanda** passed 30/30 in all runs of both suites and returned to 54 MiB with fresh CDP sessions.
- **Moli** passed 30/30 in all runs of both suites, dropping from 296 MiB (1 tab) to 114 MiB with fresh contexts (about half of Chrome's 224 MiB).
- **\*Obscura** passed 30/30 in all three Suite 2A runs and 2 of 3 Suite 2B runs (29/30 in run 1, missing `react.dev/learn` once).
- **Blood Browser** timed out on `react.dev/learn` and `blood-lang.org` across all 3 runs of Suite 2A (20–21/30). With fresh contexts in Suite 2B, `react.dev/learn` passed, while `blood-lang.org` still timed out 1 to 4 times per run (26–29/30).
- **Cloudflare Kitesurf (Docker)** passed 30/30 in all runs of both suites, starting at 359–360 MiB PSS before loading any page and ending at 539–593 MiB PSS. Cloudflare's README reports ~44 MiB on Cloudflare Workers, where `workerd` is shared across isolates; self-hosted Docker pays the full `workerd` process footprint.

### Suite 3: four pages at once

4 static docs, 4 SSR pages, and 4 CSR SPAs loaded concurrently (`asyncio.Semaphore(4)`), memory sampled every 150 ms. Three runs per browser; the table and chart show the run with the middle peak PSS. Plain HTTP ran once.

![Suite 3: throughput and peak memory with four pages at once](charts/suite3-concurrency.png)

| Engine | Setup | Passed | Wall time | Pages / s | Peak memory |
| --- | --- | ---: | ---: | ---: | ---: |
| **Plain HTTP (`curl_cffi`)** | 4 async HTTP requests | 8 / 12 | 0.51 s | 23.53 | 74 MiB |
| **Lightpanda 1.0.11** | 4 CDP connections / 1 server | 12 / 12 | 4.25 s | 2.82 | 231 MiB |
| **Blood Browser 0.1.12** | 4 contexts / 1 browser | 12 / 12 | 7.69 s | 1.56 | 446 MiB |
| **Moli 1.1.38** | 4 contexts / 1 browser | 12 / 12 | 8.41 s | 1.43 | 304 MiB |
| **Chrome Headless Shell** | 4 contexts / 1 browser | 12 / 12 | 8.61 s | 1.39 | 625 MiB |
| **Camoufox 0.5.11** | 4 contexts / 1 browser | 12 / 12 | 12.93 s | 0.93 | 1,503 MiB |
| **Obscura 0.3.0** | 4 contexts / 1 browser | 12 / 12 | 13.32 s | 0.90 | 391 MiB |
| **Cloudflare Kitesurf 2026.12.7** | 4 pages / 1 default context | 11 / 12 | 16.25 s | 0.74 | 802 MiB |

- **Lightpanda 1.0.11** allows one browser context per CDP connection. Four `browser.new_context()` calls on a single CDP connection passed 1 of 12 pages (`Cannot have more than one browser context at a time`). Four separate CDP connections to one `lightpanda serve` process passed 12 of 12 in 4.25 s at 231 MiB PSS.
- **Moli 1.1.38**, **Obscura 0.3.0**, and **Blood Browser 0.1.12** all handled four concurrent `browser.new_context()` calls over one CDP connection cleanly (12/12 in every run).
- **Cloudflare Kitesurf 2026.12.7** supports only its single default context (`browser.contexts[0]`). Running 4 concurrent pages in that context passed 11/12 in 16.25 s at 802 MiB PSS (failing `crates.io/crates/tokio`); opening 4 separate CDP connections to the same container gave 11/12 in 16.32 s at 873 MiB PSS.

## Earlier macOS run

`results-macos-arm64/` holds our initial 5-engine run on an Apple M3 Pro (36 GB RAM, 28 December 2026). Python and Camoufox ran under Rosetta there, and memory was RSS (which double-counts shared Chromium pages). Use `results-linux-x86_64/` for engine comparisons.

## Limits

- 30 public pages that we chose, read from one datacenter on one day. Page times include network latency.
- **Kitesurf deployment mode:** we benchmarked Kitesurf in its official self-hosted Docker image (`ghcr.io/cloudflare/kitesurf:2026.12.7`) with the container's default `KITESURF_NATIVE_EVAL=1` (native V8 eval, faster than Cloudflare Workers' `boa` WASM fallback). On Cloudflare's managed Workers runtime, `workerd` baseline memory is amortized across isolates rather than dedicated to a single container.
- **Scope:** we test headless HTML/Markdown extraction over Playwright CDP (pass rate, latency, RAM retention, concurrency). We do not benchmark visual screenshot fidelity, PDF export, or each engine's own CLI/MCP wrapper.
- Context.dev publishes its own Blood Browser test on real pages (1,900 MB vs 2,832 MB for Chromium, 1.5x less). We measured 1.1x less in Suite 1 (428 vs 481 MiB PSS) and 1.4x less at 4x concurrency (446 vs 625 MiB PSS).

## Reproducing the benchmark

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium-headless-shell
camoufox fetch
./download_bins.sh
docker pull ghcr.io/cloudflare/kitesurf:2026.12.7

python run_http.py --rounds 3
python run_browsers.py --rounds 3 --suites 1,2a,2b,3
python analyze.py
python render_charts.py
```

Results go to `results/`. Set `BENCH_OUT_DIR` to target another folder, e.g. `BENCH_OUT_DIR=$PWD/results-linux-x86_64 python render_charts.py` to redraw the charts, or pass engine names to `run_browsers.py` (for example `python run_browsers.py --rounds 3 --suites 1 moli obscura kitesurf`).

### Tested binaries (SHA256 of the unpacked file)

| Engine | Linux x86_64 | macOS arm64 |
| --- | --- | --- |
| Blood Browser 0.1.12 | `d524402e482037fadcc42c19e8c83285f8bb3b5443ee7105deafb7d771e08c08` | `99c524a7a932ea9b488ee0bec560ad8a389326d085e4774e954b72915f71bd84` |
| Lightpanda 1.0.11 | `8734662871929c56651670a4ce382d5a08e8aa701db5cff333fff8296a1ec120` | `0abcfce928daa82d7ff7235351abc5b3f4fe906f5ce7a87d3765cced1e01ca53` |
| Moli 1.1.38 | `67453c39d1b5657b2f8d8ac2831790c9cf1254edee17bec15762315e8ed163ba` | `b3a56df868f4afe20fd6d37a0317c63ee976ad2da6fadeea08a91cf9b016e27a` |
| Obscura 0.3.0 | `c457242eb91f7c10fbadbc3808f1b21f4f16d35e4fd74a97afa8a60f038d7af6` | `ac4e36617fdf7fb8c1377191d30b8dd650a883debc3acc965a6b3785ec008097` |

- **Cloudflare Kitesurf 2026.12.7**: `ghcr.io/cloudflare/kitesurf@sha256:1eb607fb2cf06866323eb72e911829c3ca9c682eebea15d3460013e7d5d0ee67`

## Repository layout

- `corpus.json`: the 30 public URLs and the text assertions each page must satisfy
- `extract.py`: HTML to Markdown (`selectolax` + `html-to-markdown`), identical for every engine
- `host.py`: host facts and full process-tree memory (RSS, plus PSS on Linux and container host PID)
- `download_bins.sh`: downloads pinned releases of Blood Browser, Lightpanda, Moli, and Obscura
- `run_http.py`: Suites 1 and 3 for plain HTTP
- `run_browsers.py`: Suites 1, 2A, 2B, and 3 for all seven browsers
- `analyze.py`: medians, word recall against Chrome, and `summary.json`
- `render_charts.py`: generates the three PNG charts in `charts/`
- `.github/workflows/linux.yml`: reproducible Linux x86_64 runner workflow
- `results-linux-x86_64/`, `results-macos-arm64/`: raw run metrics without third-party page text

## License

MIT
