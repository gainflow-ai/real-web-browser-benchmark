<a href="https://gainflow.ai/blog/headless-browser-benchmark-real-web?utm_source=github&utm_medium=readme&utm_campaign=browser-benchmark">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="charts/banner-dark.png">
    <img alt="23 of 30 live pages did not need a headless browser. Plain HTTP returned 10 of 10 static docs, 12 of 12 server-rendered pages and 1 of 8 client-rendered pages." src="charts/banner.png" width="100%">
  </picture>
</a>

# Real-Web Headless Browser Benchmark

Plain HTTP and seven headless browsers on the same **30 live public pages**: Cloudflare Kitesurf, Lightpanda, Moli, Obscura, Blood Browser, Camoufox and Chrome. Speed, memory over time, and four pages at once. Every script and raw result is in this repository.

**[Interactive charts](https://gainflow.ai/blog/headless-browser-benchmark-real-web?utm_source=github&utm_medium=readme&utm_campaign=browser-benchmark)** · [Results](#results) · [Which one to use](#which-one-to-use) · [Method](#full-results) · [Run it yourself](#reproducing-the-benchmark) · [Gainflow](https://gainflow.ai/?utm_source=github&utm_medium=readme&utm_campaign=browser-benchmark)

## Results

1 January 2027, one Linux x86_64 machine, three rounds.

| Engine | Pages passed | Time, same 23 pages | Peak memory, one page | Peak memory, four pages |
| --- | ---: | ---: | ---: | ---: |
| **Plain HTTP** (`curl_cffi`) | 23 / 30 | **115 ms** | **75 MiB** | **75 MiB** |
| **Lightpanda** 1.0.12 | 30 / 30 | **231 ms** | **138 MiB** | **194 MiB** |
| **Blood Browser** 0.1.14 | 30 / 30 | 427 ms | 349 MiB | 521 MiB |
| **Chrome** Headless Shell | 30 / 30 | 468 ms | 492 MiB | 724 MiB |
| **Moli** 1.1.39 | 30 / 30 | 498 ms | 269 MiB | 300 MiB |
| **Camoufox** 0.5.11 | 30 / 30 | 761 ms | 1,213 MiB | 1,457 MiB |
| **Obscura** 0.3.0 | 29 / 30 | 793 ms | 310 MiB | 350 MiB |
| **Cloudflare Kitesurf** 2026.12.7, in Docker | 29 / 30 | 1.25 s | 736 MiB | 774 MiB |

Time is the median to the full page on the 23 pages that plain HTTP could read too, without the scripted wait after `load`. Obscura returned 22 of the 23, so its median covers 22. Kitesurf ran in Cloudflare's own Docker image, not on Workers, which it is built for.

### Since the 30 December run

Lightpanda, Moli, Blood Browser and `curl_cffi` are newer versions. The GitHub runner also has another CPU (EPYC 9V74, was 9V45), and browsers that did not change moved too: Chrome 418 to 468 ms on the same pages and 625 to 724 MiB with four pages. Compare engines inside one run. We ran Chrome, Lightpanda and Moli a second time the same day ([`linux-results-53213300393`](https://github.com/gainflow-ai/real-web-browser-benchmark/tree/linux-results-53213300393), Suite 1 only):

| Time, same 23 pages, Chrome divided by engine | 30 December | 1 January, full run | 1 January, second run |
| --- | ---: | ---: | ---: |
| Lightpanda (1.0.11, then 1.0.12) | 1.34x | 2.02x | 1.59x |
| Moli (1.1.38, then 1.1.39) | 0.67x | 0.94x | 0.91x |

- **Moli 1.1.39** was close to Chrome on speed in both runs (498 and 542 ms against 468 and 492 ms). 1.1.38 was well behind (625 against 418 ms). Peak memory on one page went from 248 to 269 and 266 MiB.
- **Lightpanda 1.0.12** took 231 ms in one run and 309 ms in the other (1.0.11: 312 ms). We do not count that as a speed-up.
- **Blood Browser 0.1.14** passed 30 of 30 pages (0.1.12: 29). Its one failed run was a refused connection. Peak memory went down on one page (428 to 349 MiB) and up with four (446 to 521 MiB), in one run each.

### Speed

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="charts/suite1-speed-and-pass-dark.png">
    <img alt="Median time on the same 23 pages. Plain HTTP 115 ms, Lightpanda 231 ms, Blood Browser 427 ms, Chrome 468 ms, Moli 498 ms, Camoufox 761 ms, Obscura 793 ms, Kitesurf 1.25 s." src="charts/suite1-speed-and-pass.png" width="100%">
  </picture>
</p>

Plain HTTP was 4.1x faster than Chrome on the pages it could read. Lightpanda was 2.0x faster (1.6x in the second run) and Blood Browser 1.1x faster. Kitesurf took 2.7x as long as Chrome.

### Memory over 30 page loads

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="charts/ram-growth-30-steps-dark.png">
    <img alt="Memory in MiB after 30 page loads in one tab. Kitesurf 597 MiB, Chrome 349, Moli 309, Obscura 231, Blood Browser 135, Lightpanda 115. Camoufox ended at 1,092." src="charts/ram-growth-30-steps.png" width="100%">
  </picture>
</p>

Kitesurf in Docker used more memory than Chrome. Its container held 361 MiB before the first page and 597 MiB after 30 page loads in one tab. On Workers, which we did not test, [Cloudflare measures](https://kitesurf.dev/benchmarks) a median of 31 MiB for the HTML of a page. Blood Browser failed 9 of these 30 loads.

### Four pages at once

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="charts/suite3-concurrency-dark.png">
    <img alt="Peak memory with four pages open. Plain HTTP 75 MiB, Lightpanda 194, Moli 300, Obscura 350, Blood Browser 521, Chrome 724, Kitesurf 774, Camoufox 1,457." src="charts/suite3-concurrency.png" width="100%">
  </picture>
</p>

Moli took 8.1 s for the 12 pages and Chrome 8.4 s. Lightpanda is lighter still, but it allows one browser context per connection. Four `browser.new_context()` calls on one connection passed 1 of 12 pages; four connections passed all 12.

## Which one to use

| When | Use | Why |
| --- | --- | --- |
| The HTML already has the content | **Plain HTTP** | All 22 static and server-rendered pages came back complete |
| The page builds itself with JavaScript | **Lightpanda** | Passed all 30 pages with the lowest memory of the 7 browsers |
| Your code opens many contexts on one connection | **Moli** | Passed all 30, at 2.4x less memory than Chrome with four pages open |
| You need the browser your users have | **Chrome** | Passed all 30, at 3.7x the memory of Lightpanda with four pages open |

## Try your own page

We ran this because we build [Gainflow](https://gainflow.ai/?utm_source=github&utm_medium=readme&utm_campaign=browser-benchmark), a web data API for AI agents. It reads a page with plain HTTP first and opens a browser only when it has to. One command, no account:

```bash
npx -y gainflow-cli@latest scrape https://gainflow.ai/pricing --keyless
```

Or paste a link on [gainflow.ai](https://gainflow.ai/?utm_source=github&utm_medium=readme&utm_campaign=browser-benchmark). One of the 30 pages in this benchmark is our own pricing page.

## Full results

The eight engines:

- **Plain HTTP (`curl_cffi` 0.18.0)**: no browser at all.
- **Lightpanda 1.0.12**: headless browser in Zig with V8, driven over Playwright CDP.
- **Chrome Headless Shell (`chromium_headless_shell-1234`, Chrome 151.0.7922.34)**: the Chromium reference, driven by Playwright 1.62.0. That is not the newest Playwright: pip resolves to 1.62.0 next to the current Camoufox package.
- **Blood Browser 0.1.14**: headless browser written in Blood with its own JavaScript engine, driven over Playwright CDP.
- **Moli 1.1.39**: headless browser in Rust with V8 and on-demand layout, driven over Playwright CDP.
- **Camoufox 0.5.11**: headless browser based on Firefox.
- **Obscura 0.3.0**: headless browser in Rust with V8 and a native rendering engine, driven over Playwright CDP.
- **Cloudflare Kitesurf 2026.12.7 (Docker)**: Cloudflare's Rust/WASM headless browser running in its official `workerd` container (`ghcr.io/cloudflare/kitesurf:2026.12.7`), driven over Playwright CDP.

Machine: AMD EPYC 9V74 80-Core Processor, 4 cores, 15.6 GiB RAM, Ubuntu 24.04 ([workflow](.github/workflows/linux.yml), full run [`linux-results-53204938462`](https://github.com/gainflow-ai/real-web-browser-benchmark/tree/linux-results-53204938462)). Memory is PSS of the full browser process tree (the host PID of `workerd` for Kitesurf's container), which counts shared pages once. Plain HTTP is a single process, so its figure is RSS.

### Suite 1: 30 pages x 3 rounds (90 runs per engine, 720 total)

Every round starts a fresh browser. Every page has a 15 s timeout, waits for `load`, then waits the same fixed settle time in every browser (0 ms on static docs, 500 ms on SSR pages, 2,000 ms on CSR SPAs). All HTML goes through one open-source extractor (`selectolax` and `html-to-markdown`).

| Engine | Pages passed (2 of 3 rounds) | Runs passed | Static · SSR · CSR | p50 (with wait) | p95 (with wait) | Peak memory |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| **Plain HTTP (`curl_cffi`)** | 23 / 30 | 69 / 90 | 10/10 · 12/12 · 1/8 | 115 ms | 213 ms | 75 MiB |
| **Lightpanda 1.0.12** | 30 / 30 | 90 / 90 | 10/10 · 12/12 · 8/8 | 731 ms | 2.94 s | 138 MiB |
| **Chrome Headless Shell** | 30 / 30 | 90 / 90 | 10/10 · 12/12 · 8/8 | 961 ms | 4.90 s | 492 MiB |
| **Blood Browser 0.1.14** | 30 / 30 | 89 / 90 | 10/10 · 12/12 · 8/8 | 1.08 s | 5.41 s | 349 MiB |
| **Moli 1.1.39** | 30 / 30 | 90 / 90 | 10/10 · 12/12 · 8/8 | 1.12 s | 4.82 s | 269 MiB |
| **Camoufox 0.5.11** | 30 / 30 | 90 / 90 | 10/10 · 12/12 · 8/8 | 1.30 s | 5.61 s | 1,213 MiB |
| **Obscura 0.3.0** | 29 / 30 | 87 / 90 | 10/10 · 11/12 · 8/8 | 1.31 s | 5.72 s | 310 MiB |
| **Cloudflare Kitesurf 2026.12.7** | 29 / 30 | 87 / 90 | 10/10 · 12/12 · 7/8 | 1.69 s | 4.79 s | 736 MiB |

- `p50 (with wait)` and `p95 (with wait)` include the scripted post-load settle time, which plain HTTP does not have, and for HTTP cover only the 23 passing pages. Compare raw speed with the [Results](#results) table.
- **Plain HTTP** passed all 10 static docs, all 12 SSR pages, and 1 of 8 CSR SPAs (`angular.dev/overview`).
- **Lightpanda, Chrome, Moli, and Camoufox** passed 30/30 pages and 90/90 runs with 0 errors.
- **Blood Browser** rendered all 8 CSR SPAs. Its one failed run was `ERR_CONNECTION_REFUSED` on `news.ycombinator.com` in round 3.
- **Obscura** missed pricing assertions (`pro`, `$25`) on `supabase.com/pricing` in all 3 rounds.
- **Cloudflare Kitesurf (Docker)** missed `crates.io/crates/tokio` (CSR Ember SPA) in all 3 rounds and passed everything else, with no restart. In the 30 December run its container stalled once and passed 77 / 90.
- Median word recall against Chrome was **1.000** for every browser (plain HTTP too) on the pages it passed.

### Suites 2A and 2B: memory over 30 page loads

Six live pages (`books.toscrape.com`, `quotes.toscrape.com/js/`, `gainflow.ai/pricing`, `react.dev/learn`, `todomvc.com/examples/react/dist/`, `blood-lang.org`) opened in turn, five times. Three runs per browser; the tables and charts show the run with the middle peak PSS.

| Engine | 2A: one tab (loads passed, idle to step 30, peak) | 2B: fresh context / CDP session per page |
| --- | --- | --- |
| **Lightpanda 1.0.12** | 30 / 30, 19 to 115 MiB (peak 130 MiB) | 30 / 30, 15 to 54 MiB (peak 55 MiB) |
| **Moli 1.1.39** | 30 / 30, 63 to 309 MiB (peak 309 MiB) | 30 / 30, 63 to 126 MiB (peak 145 MiB) |
| **Obscura 0.3.0** | 30 / 30, 32 to 231 MiB (peak 233 MiB) | 30 / 30, 32 to 181 MiB (peak 181 MiB) |
| **Blood Browser 0.1.14** | 21 / 30, 17 to 135 MiB (peak 135 MiB) | 26 / 30, 17 to 91 MiB (peak 93 MiB) |
| **Chrome Headless Shell** | 30 / 30, 123 to 349 MiB (peak 406 MiB) | 30 / 30, 122 to 191 MiB (peak 233 MiB) |
| **Cloudflare Kitesurf 2026.12.7** | 30 / 30, 361 to 597 MiB (peak 659 MiB) | 30 / 30, 359 to 551 MiB (peak 617 MiB) |
| **Camoufox 0.5.11** | 30 / 30, 170 to 1,092 MiB (peak 1,092 MiB) | 30 / 30, 170 to 835 MiB (peak 1,160 MiB) |

- Because Lightpanda and Kitesurf expose a single context per connection/browser, Suite 2B opens a fresh CDP connection per page (creating a new context on Lightpanda, and opening/closing a fresh page + clearing cookies on Kitesurf's default context) while keeping the server process running.
- **Lightpanda** passed 30/30 in all runs of both suites and returned to 54 MiB with fresh CDP sessions.
- **Moli** passed 30/30 in all runs of both suites, dropping from 309 MiB (1 tab) to 126 MiB with fresh contexts (Chrome: 191 MiB).
- **Obscura** passed 30/30 in all runs of both suites.
- **Blood Browser** failed on `react.dev/learn` and `blood-lang.org` in all 3 runs of Suite 2A (20 to 21/30). With fresh contexts in Suite 2B, `react.dev/learn` passed, while `blood-lang.org` still failed 3 or 4 times per run (26 to 27/30).
- **Cloudflare Kitesurf (Docker)** passed 30/30 in all runs of both suites, starting at 359 to 361 MiB PSS before loading any page and ending at 551 to 597 MiB PSS in the runs shown. Its README gives similar figures for the image: about 350 MiB at idle and 550 MiB after pages. Cloudflare's own [benchmarks](https://kitesurf.dev/benchmarks) run on Workers and report a median of 31 MiB for HTML (read 30 December 2026).

### Suite 3: four pages at once

4 static docs, 4 SSR pages, and 4 CSR SPAs loaded concurrently (`asyncio.Semaphore(4)`), memory sampled every 150 ms. Three runs per browser; the tables and charts show the run with the middle peak PSS. Plain HTTP ran once.

| Engine | Setup | Passed | Wall time | Pages / s | Peak memory |
| --- | --- | ---: | ---: | ---: | ---: |
| **Plain HTTP (`curl_cffi`)** | 4 async HTTP requests | 8 / 12 | 0.63 s | 19.14 | 75 MiB |
| **Lightpanda 1.0.12** | 4 CDP connections / 1 server | 12 / 12 | 4.70 s | 2.55 | 194 MiB |
| **Blood Browser 0.1.14** | 4 contexts / 1 browser | 12 / 12 | 7.84 s | 1.53 | 521 MiB |
| **Moli 1.1.39** | 4 contexts / 1 browser | 12 / 12 | 8.10 s | 1.48 | 300 MiB |
| **Chrome Headless Shell** | 4 contexts / 1 browser | 12 / 12 | 8.41 s | 1.43 | 724 MiB |
| **Camoufox 0.5.11** | 4 contexts / 1 browser | 12 / 12 | 13.51 s | 0.89 | 1,457 MiB |
| **Obscura 0.3.0** | 4 contexts / 1 browser | 12 / 12 | 13.94 s | 0.86 | 350 MiB |
| **Cloudflare Kitesurf 2026.12.7** | 4 pages / 1 default context | 11 / 12 | 18.20 s | 0.66 | 774 MiB |

- **Lightpanda 1.0.12** allows one browser context per CDP connection. Four `browser.new_context()` calls on a single CDP connection passed 1 of 12 pages (`Cannot have more than one browser context at a time`). Four separate CDP connections to one `lightpanda serve` process passed 12 of 12 in 4.70 s at 194 MiB PSS.
- **Moli 1.1.39** and **Blood Browser 0.1.14** handled four concurrent `browser.new_context()` calls over one CDP connection in every run (12/12). **Obscura 0.3.0** passed 12/12 in two runs and 9/12 in one, which took 43.5 s.
- **Cloudflare Kitesurf 2026.12.7** supports only its single default context (`browser.contexts[0]`). Running 4 concurrent pages in that context passed 11/12 in 18.20 s at 774 MiB PSS (failing `crates.io/crates/tokio`). With 4 separate CDP connections to the same container, the middle run passed 11/12 in 18.37 s at 857 MiB PSS, and one of the three runs stalled: 7/12 in 488 s, peak 4,246 MiB.

## Earlier macOS run

`results-macos-arm64/` holds our initial 5-engine run on an Apple M3 Pro (36 GB RAM, 28 December 2026). Python and Camoufox ran under Rosetta there, and memory was RSS (which double-counts shared Chromium pages). Use `results-linux-x86_64/` for engine comparisons.

## Limits

- 30 public pages that we chose, so 23 of 30 is not a share of the whole web. Read from one datacenter on one day; the same 23 pages passed plain HTTP on Linux and macOS. Page times include network latency.
- **Kitesurf deployment mode:** we benchmarked Kitesurf in its official self-hosted Docker image (`ghcr.io/cloudflare/kitesurf:2026.12.7`) with the container's default `KITESURF_NATIVE_EVAL=1` (native V8 eval, faster than Cloudflare Workers' `boa` WASM fallback). On Cloudflare's managed Workers runtime, `workerd` baseline memory is amortized across isolates rather than dedicated to a single container.
- **Scope:** we test headless HTML/Markdown extraction over Playwright CDP (pass rate, latency, RAM retention, concurrency). We do not benchmark visual screenshot fidelity, PDF export, or each engine's own CLI/MCP wrapper.
- Context.dev publishes its own Blood Browser test on real pages (1,900 MB vs 2,832 MB for Chromium, 1.5x less). We measured 1.4x less both in Suite 1 (349 vs 492 MiB PSS) and at 4x concurrency (521 vs 724 MiB PSS).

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
| Blood Browser 0.1.14 | `54abd7f0cb42145f693a6f00c7dc41aefec8b1a920459214084040d1412be7ef` | `9bc5de89aa49ea70b0384038dcc4b0a37ec0f2f9f2b6380aa913bf1f5ee49e9a` |
| Lightpanda 1.0.12 | `a7b96c2317f02e88c268587a1907834b88dcb89705d402bdd8928620202cb060` | `4d7687c0ef47dc4e3c14dec19c205551056e89fdd947908d7e1445c4c3f409ec` |
| Moli 1.1.39 | `5b6e83b939dda8649bf5288da273dc9cd110d7522f35cf8ed60c0115e8ae1205` | `e536066e9e920f955f01b2eaaa6d843876856c9d5d4bfbbe6f59a1ceb82e08bf` |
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
- `render_charts.py`: draws the images in `charts/`, light and dark, from `summary.json`
- `.github/workflows/linux.yml`: reproducible Linux x86_64 runner workflow
- `results-linux-x86_64/`, `results-macos-arm64/`: raw run metrics without third-party page text

## License

MIT. Made by [Gainflow](https://gainflow.ai/?utm_source=github&utm_medium=readme&utm_campaign=browser-benchmark), a web data API for AI agents.
