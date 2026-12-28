# Real-Web Headless Browser Benchmark

Reproducible benchmark comparing five web fetching and rendering engines on **30 live public web pages** across three rounds (450 live page runs), plus two 30-step memory-retention suites and a 4x concurrency suite:

- **Plain HTTP (`curl_cffi` 0.17.0 + Rust `html-to-markdown` 3.24.0)**: no browser at all.
- **Lightpanda 1.0.11**: Zig headless browser embedding V8, driven over Playwright CDP.
- **Chrome Headless Shell (`chromium_headless_shell-1255`)**: Chromium reference baseline via Playwright.
- **Blood Browser 0.1.12**: from-scratch headless browser written in Blood with a custom bytecode JS interpreter, driven over Playwright CDP.
- **Camoufox 0.5**: Firefox-based headless browser.

By [Gainflow](https://gainflow.ai). Every script and raw result is here. One of the 30 pages is our own pricing page.

Full writeup and interactive charts: [gainflow.ai/blog/headless-browser-benchmark-real-web](https://gainflow.ai/blog/headless-browser-benchmark-real-web)

## Key findings (Dec 28, 2026, Apple M3 Pro, 36 GB RAM)

**23 of our 30 pages did not need a headless browser.** We picked the pages, so this is not a share of the whole web.

Median time on the same 23 pages for every engine, without the scripted wait after load:

| Engine | Same 23 pages | Against Chrome |
| --- | ---: | ---: |
| **Plain HTTP (`curl_cffi`)** | **167 ms** | 5.3x faster |
| **Lightpanda 1.0.11** | **497 ms** | 1.8x faster |
| **Chrome Headless Shell** | 890 ms | reference |
| **Blood Browser 0.1.12** | 936 ms | 5% slower |
| **Camoufox 0.5** | 3.57 s | 4.0x slower |

These are the numbers to compare engines with. The p50 and p95 columns below include the scripted wait of 0 to 2 s, which plain HTTP does not have, and for HTTP they cover only the 23 pages it passed.

![Suite 1: 30 live pages across 3 rounds](charts/suite1-speed-and-pass.png)

### Suite 1: 30 live public pages x 3 rounds (90 runs per engine)

Every round starts a fresh browser process so memory retention from earlier rounds does not bias single-page latency. Every page uses a 15 s timeout, Playwright `load` wait, identical post-load settle windows (0 ms on static docs, 500 ms on modern SSR, 2,000 ms on pure CSR SPAs), and the same open-source extractor (`selectolax` + Rust `html-to-markdown`).

| Engine | URLs passed (>=2/3) | Runs passed | Static / SSR / CSR | Median recall vs Chrome | p50 (URL medians) | p95 (URL medians) | Peak RSS |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| **Plain HTTP (`curl_cffi`)** | 23 / 30 | 69 / 90 | 10/10 · 12/12 · 1/8 | 1.000 | **167 ms** | **581 ms** | **147 MiB** |
| **Lightpanda 1.0.11** | **30 / 30** | **90 / 90** | 10/10 · 12/12 · 8/8 | 1.000 | **914 ms** | **3.52 s** | **238 MiB** |
| **Chrome Headless Shell** | **30 / 30** | **90 / 90** | 10/10 · 12/12 · 8/8 | 1.000 (ref) | 1.24 s | 5.99 s | 821 MiB |
| **Blood Browser 0.1.12** | **30 / 30** | 89 / 90 | 10/10 · 12/12 · 8/8 | 1.000 | 1.46 s | 6.51 s | 628 MiB |
| **Camoufox 0.5** | **30 / 30** | **90 / 90** | 10/10 · 12/12 · 8/8 | 1.000 | 4.02 s | 9.07 s | 2,434 MiB |

Notes:
- **Plain HTTP** handled all 10 static docs, all 12 modern SSR framework/pricing pages, and 1 of 8 CSR targets (`angular.dev/overview`).
- **Blood Browser 0.1.12** rendered all 8 pure CSR SPAs (`crates.io`, Swagger UI, TodoMVC React/Vue, JS quotes, JS commerce) from scratch without Chromium or V8, passing 89/90 runs (one 15 s timeout on `blood-lang.org` in round 2). Without the scripted wait it was 5% slower than Chrome Headless Shell on the same 23 pages (936 ms vs 890 ms). Its single-page peak RSS was 628 MiB vs Chrome's 821 MiB (1.3x less).
- **Lightpanda 1.0.11** passed 90/90 runs with the fastest browser p50 (914 ms) and p95 (3.52 s), 1.000 p10/median recall vs Chrome, and 238 MiB peak RSS (3.4x less than Chrome, 2.6x less than Blood Browser).

---

### Suites 2A & 2B: Memory retention across 30 live navigations

Six live pages (`books.toscrape.com`, `quotes.toscrape.com/js/`, `gainflow.ai/pricing`, `react.dev/learn`, `todomvc.com/examples/react/dist/`, `blood-lang.org`) cycled 5 times (30 steps).

![Suites 2A and 2B: Persistent tab vs fresh context RAM growth](charts/ram-growth-30-steps.png)

| Engine | Suite 2A: 1 persistent tab (ok, idle -> step 30, peak) | Suite 2B: fresh context/session per page (ok, idle -> step 30, peak) |
| --- | --- | --- |
| **Lightpanda 1.0.11** | **30 / 30**, 29 -> **185 MiB** (peak **202 MiB**) | **30 / 30**, 22 -> **162 MiB** (peak **162 MiB**) |
| **Chrome Headless Shell** | **30 / 30**, 117 -> 504 MiB (peak 598 MiB) | **30 / 30**, 116 -> 277 MiB (peak 277 MiB) |
| **Blood Browser 0.1.12** | **22 / 30**, 21 -> 495 MiB (peak 576 MiB) | **26 / 30**, 21 -> 179 MiB (peak 180 MiB; ~22 MiB between spikes) |
| **Camoufox 0.5** | **30 / 30**, 532 -> 2,532 MiB (peak 2,541 MiB) | **30 / 30**, 530 -> 2,291 MiB (peak 2,314 MiB) |

Important finding from comparing **Suite 2A** and **Suite 2B**:
- In **Suite 2A (persistent tab)**, Blood Browser's RSS grows 23x from 21 MiB idle to 495 MiB (peak 576 MiB), and `todomvc-react` starts timing out on steps 11, 17, 23, and 29 alongside `blood-lang.org` on steps 12, 18, 24, and 30.
- In **Suite 2B (fresh context closed after every page)**, closing the context in Blood Browser **does** release memory back to ~22 MiB on ordinary pages and fixes all `todomvc-react` timeouts (5/5 passed). However, `blood-lang.org` still spikes RSS to ~175 MiB and times out 4/5 times (steps 6, 12, 24, 30).
- **Lightpanda** completes 30/30 in both modes with the lowest peak RSS (202 MiB persistent, 162 MiB fresh CDP session).

---

### Suite 3: 4x concurrent rendering across 12 mixed live pages

4 static docs + 4 modern SSR + 4 pure CSR SPAs fetched at 4x concurrency while polling full process-tree RSS every 150 ms.

![Suite 3: 4x concurrency throughput and peak RAM](charts/suite3-concurrency.png)

| Engine | Concurrency setup | Passed | Wall time | Pages / sec | Peak RSS |
| --- | --- | ---: | ---: | ---: | ---: |
| **Plain HTTP (`curl_cffi`)** | 4 async HTTP requests | 8 / 12 (0/4 CSR) | **1.09 s** | **10.96** | **148 MiB** |
| **Lightpanda 1.0.11** | 4 CDP connections / 1 server* | **12 / 12** | **5.99 s** | **2.00** | **278 MiB** |
| **Blood Browser 0.1.12** | 4 contexts / 1 CDP | **12 / 12** | 9.44 s | 1.27 | 769 MiB |
| **Chrome Headless Shell** | 4 contexts / 1 browser | **12 / 12** | 9.63 s | 1.25 | 1,128 MiB |
| **Camoufox 0.5** | 4 contexts / 1 browser | **12 / 12** | 13.87 s | 0.87 | 2,864 MiB |

*\*Lightpanda caveat:* opening 4 concurrent `browser.new_context()` calls on a single Playwright CDP connection fails in Lightpanda 1.0.11 (`Target.createBrowserContext: Cannot have more than one browser context at a time`), passing only 1/12 pages. Opening 4 separate `connect_over_cdp()` connections to the same `lightpanda serve` daemon passes **12/12 in 5.99 s at 278 MiB peak RSS** (2.8x less RAM than Blood Browser, 4.1x less than Chrome Headless Shell, and 1.6x faster than both).

## Limits

- The memory suites (2A, 2B) and the concurrency suite (3) are one run per engine on one Mac.
- RSS counts memory shared between processes more than once, which works against multi-process browsers such as Chrome. On Linux the scripts also record PSS.
- Python and Playwright ran as an Intel build under Rosetta. The Blood Browser, Lightpanda and Chrome Headless Shell binaries were native arm64. Camoufox was an Intel build too, so its times and memory are likely worse here than on a native build.
- Context.dev publishes its own test on real pages: 1,900 MB for Blood Browser against 2,832 MB for Chromium, 1.5x less. With four pages open we measured 1.5x less too.

---

## Reproducing the benchmark

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium-headless-shell
camoufox fetch
./download_bins.sh

python run_http.py --rounds 3
python run_browsers.py --rounds 3 --suites 1,2a,2b,3
python analyze.py
python render_charts.py
```

### Tested binary hashes (macOS arm64)

- `blood-browser-macos-arm64` (v0.1.12, 25,660,512 bytes): `99c524a7a932ea9b488ee0bec560ad8a389326d085e4774e954b72915f71bd84`
- `lightpanda-aarch64-macos` (v1.0.11, 92,600,728 bytes): `0abcfce928daa82d7ff7235351abc5b3f4fe906f5ce7a87d3765cced1e01ca53`

## Repository layout

- `corpus.json`: 30 open public URLs and required substring assertions
- `extract.py`: shared open-source HTML-to-Markdown extractor (`selectolax` + `html-to-markdown`)
- `host.py`: host facts and process-tree memory (RSS, plus PSS on Linux)
- `run_http.py`: Suites 1 and 3 for plain HTTP (`curl_cffi`)
- `run_browsers.py`: Suites 1, 2A, 2B, and 3 for Chrome Headless Shell, Lightpanda, Blood Browser, and Camoufox
- `analyze.py`: computes 3-round medians, word-set recall vs Chrome, and writes `results/summary.json`
- `render_charts.py`: renders the 2x Retina PNG charts under `charts/`
- `results/`: sanitized per-run numeric metrics (`suite1_*.jsonl`, `suite2a_*.json`, `suite2b_*.json`, `suite3_*.json`, `summary.json`) without redistributing third-party webpage HTML/Markdown

## License

MIT
