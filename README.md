# Real-Web Headless Browser Benchmark

Five ways to read a web page, measured on **30 live public pages**: three rounds per page (450 page runs), two 30-step memory suites and a 4x concurrency suite.

- **Plain HTTP (`curl_cffi` 0.17.0)**: no browser at all.
- **Lightpanda 1.0.11**: headless browser in Zig with V8, driven over Playwright CDP.
- **Chrome Headless Shell (`chromium_headless_shell-1255`)**: the reference, driven by Playwright.
- **Blood Browser 0.1.12**: headless browser written in Blood with its own JavaScript engine, driven over Playwright CDP.
- **Camoufox 0.5.11**: headless browser based on Firefox.

By [Gainflow](https://gainflow.ai). Every script and raw result is here. One of the 30 pages is our own pricing page.

Writeup with interactive charts: [gainflow.ai/blog/headless-browser-benchmark-real-web](https://gainflow.ai/blog/headless-browser-benchmark-real-web)

## Key findings (28 December 2026, Linux x86_64)

**23 of our 30 pages did not need a headless browser.** We picked the pages, so this is not a share of the whole web. The same 23 pages passed on Linux and on a Mac.

Median time on those 23 pages, the same pages for every engine, without the scripted wait after load:

| Engine | Same 23 pages | Against Chrome |
| --- | ---: | ---: |
| **Plain HTTP (`curl_cffi`)** | 107 ms | 4.0x faster |
| **Lightpanda 1.0.11** | 267 ms | 1.6x faster |
| **Blood Browser 0.1.12** | 403 ms | 5% faster (5% slower on the Mac) |
| **Chrome Headless Shell** | 424 ms | reference |
| **Camoufox 0.5.11** | 572 ms | 1.3x slower |

Blood Browser and Chrome are too close to call: each was about 5% ahead on one of the two machines.

![Suite 1: 30 live pages across 3 rounds](charts/suite1-speed-and-pass.png)

Machine: Intel Xeon 6975P-C, 4 cores, 15 GB RAM, Ubuntu 24.04 ([workflow](.github/workflows/linux.yml)). Memory is PSS, which counts memory shared between browser processes once. Plain HTTP is a single process, so its number is RSS.

### Suite 1: 30 pages x 3 rounds (90 runs per engine)

Every round starts a fresh browser. Every page has a 15 s timeout, waits for `load`, then for the same extra time in every browser (0 ms on static docs, 500 ms on server-rendered pages, 2,000 ms on client-rendered apps). All HTML goes through one open-source extractor (`selectolax` and `html-to-markdown`).

| Engine | Pages passed (2 of 3 rounds) | Runs passed | Static · SSR · CSR | p50 | p95 | Peak memory |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| **Plain HTTP (`curl_cffi`)** | 23 / 30 | 69 / 90 | 10/10 · 12/12 · 1/8 | 107 ms | 174 ms | 75 MiB |
| **Lightpanda 1.0.11** | 30 / 30 | 90 / 90 | 10/10 · 12/12 · 8/8 | 743 ms | 2.95 s | 135 MiB |
| **Blood Browser 0.1.12** | 29 / 30 | 88 / 90 | 10/10 · 11/12 · 8/8 | 1.02 s | 5.21 s | 370 MiB |
| **Chrome Headless Shell** | 30 / 30 | 90 / 90 | 10/10 · 12/12 · 8/8 | 908 ms | 4.78 s | 491 MiB |
| **Camoufox 0.5.11** | 30 / 30 | 90 / 90 | 10/10 · 12/12 · 8/8 | 1.08 s | 4.97 s | 1,387 MiB |

- p50 and p95 include the scripted wait, which plain HTTP does not have, and for HTTP they cover only the 23 pages it passed. Compare engines with the first table.
- Plain HTTP passed all 10 static docs, all 12 server-rendered pages and 1 of 8 client-rendered apps (`angular.dev/overview`).
- Blood Browser rendered all 8 client-rendered apps. Both of its failed runs were 15 s timeouts on `blood-lang.org`.
- Median word recall against Chrome was 1.000 for every engine on the pages it passed.

### Suites 2A and 2B: memory over 30 page loads

Six pages (`books.toscrape.com`, `quotes.toscrape.com/js/`, `gainflow.ai/pricing`, `react.dev/learn`, `todomvc.com/examples/react/dist/`, `blood-lang.org`) opened in turn, five times. Three runs per browser; the table and chart show the run with the middle peak.

![Suites 2A and 2B: one tab and a fresh context per page](charts/ram-growth-30-steps.png)

| Engine | 2A: one tab (loads passed, idle to step 30, peak) | 2B: fresh context per page |
| --- | --- | --- |
| **Lightpanda 1.0.11** | 30 / 30, 19 to 109 MiB (peak 129 MiB) | 30 / 30, 15 to 53 MiB (peak 54 MiB) |
| **Blood Browser 0.1.12** | 20 / 30, 15 to 252 MiB (peak 412 MiB) | 29 / 30, 15 to 93 MiB (peak 129 MiB) |
| **Chrome Headless Shell** | 30 / 30, 124 to 348 MiB (peak 415 MiB) | 30 / 30, 123 to 222 MiB (peak 222 MiB) |
| **Camoufox 0.5.11** | 30 / 30, 195 to 1,509 MiB (peak 1,638 MiB) | 30 / 30, 169 to 876 MiB (peak 1,280 MiB) |

- In one tab, Blood Browser timed out on `todomvc-react` and `blood-lang.org` in all five cycles, in all three runs.
- With a fresh context per page it dropped back to about 17 MiB on most pages and `todomvc-react` passed. `blood-lang.org` still timed out in 1 to 5 of 5 loads, depending on the run.
- Lightpanda passed 30 of 30 both ways with the lowest peak memory of the four browsers.

### Suite 3: four pages at once

4 static docs, 4 server-rendered pages and 4 client-rendered apps, memory sampled every 150 ms. Three runs per browser, the one with the middle peak shown. Plain HTTP ran once.

![Suite 3: throughput and peak memory with four pages at once](charts/suite3-concurrency.png)

| Engine | Setup | Passed | Wall time | Pages / s | Peak memory |
| --- | --- | ---: | ---: | ---: | ---: |
| **Plain HTTP (`curl_cffi`)** | 4 async HTTP requests | 8 / 12 | 0.51 s | 23.35 | 75 MiB |
| **Lightpanda 1.0.11** | 4 CDP connections / 1 server | 12 / 12 | 4.36 s | 2.75 | 207 MiB |
| **Blood Browser 0.1.12** | 4 contexts / 1 browser | 12 / 12 | 7.60 s | 1.58 | 611 MiB |
| **Chrome Headless Shell** | 4 contexts / 1 browser | 12 / 12 | 8.10 s | 1.48 | 627 MiB |
| **Camoufox 0.5.11** | 4 contexts / 1 browser | 12 / 12 | 12.24 s | 0.98 | 1,635 MiB |

Lightpanda 1.0.11 allows one browser context per CDP connection. Four `browser.new_context()` calls on one connection passed 1 of 12 pages (`Cannot have more than one browser context at a time`). Four connections to the same `lightpanda serve` process passed 12 of 12.

## The Mac run

`results-macos-arm64/` holds our first run, on an Apple M3 Pro with 36 GB RAM. Same 23 pages: HTTP 167 ms, Lightpanda 497 ms, Chrome 890 ms, Blood Browser 936 ms, Camoufox 3.57 s. Python and Camoufox ran there as Intel builds under Rosetta, which most likely explains the slow Camoufox time. The memory and concurrency suites ran once, and memory is RSS, which counts shared memory more than once and works against Chrome. Use the Linux numbers.

## Limits

- 30 pages that we chose, read from one place on one day.
- One Linux machine in a data center. Page times include the network.
- Context.dev publishes its own test on real pages: 1,900 MB for Blood Browser against 2,832 MB for Chromium, 1.5x less. We measured 1.3x less with one page open and about the same with four.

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

Results go to `results/`. Set `BENCH_OUT_DIR` to use another folder, for example `BENCH_OUT_DIR=$PWD/results-linux-x86_64 python render_charts.py` to redraw our charts.

### Tested binaries (SHA256 of the unpacked file)

| | Linux x86_64 | macOS arm64 |
| --- | --- | --- |
| Blood Browser 0.1.12 | `d524402e482037fadcc42c19e8c83285f8bb3b5443ee7105deafb7d771e08c08` | `99c524a7a932ea9b488ee0bec560ad8a389326d085e4774e954b72915f71bd84` |
| Lightpanda 1.0.11 | `8734662871929c56651670a4ce382d5a08e8aa701db5cff333fff8296a1ec120` | `0abcfce928daa82d7ff7235351abc5b3f4fe906f5ce7a87d3765cced1e01ca53` |

## Repository layout

- `corpus.json`: the 30 public URLs and the text each page must contain
- `extract.py`: HTML to Markdown, the same for every engine
- `host.py`: host facts and memory of all browser processes (RSS, plus PSS on Linux)
- `run_http.py`: Suites 1 and 3 for plain HTTP
- `run_browsers.py`: Suites 1, 2A, 2B and 3 for the four browsers
- `analyze.py`: medians, recall against Chrome, `summary.json`
- `render_charts.py`: the charts in `charts/`
- `results-linux-x86_64/`, `results-macos-arm64/`: numbers of every run, without the text of third-party pages

## License

MIT
