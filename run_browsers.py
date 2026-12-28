"""Run Suites 1 (3 rounds), 2A (persistent tab), 2B (fresh context), and 3 (4x concurrent)."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import pathlib
import subprocess
import sys
import time
from typing import Any

from camoufox.async_api import AsyncCamoufox
from playwright.async_api import Browser, Playwright, async_playwright

from extract import check_assertions, extract_md_and_plain, tokenize_words
from host import OUT_DIR, tree_memory_mib

ROOT = pathlib.Path(__file__).resolve().parent
RAW_MD_DIR = OUT_DIR / "raw_md"
CORPUS = json.loads((ROOT / "corpus.json").read_text(encoding="utf-8"))
BINS_DIR = pathlib.Path(os.environ.get("BENCH_BINS_DIR", str(ROOT / "bins")))

SETTLE_MS = {
    "static_docs": 0,
    "modern_web": 500,
    "csr_spa": 2000,
}

EXTRA_WAIT_SELECTOR: dict[str, str] = {
    "quotes-js-delayed": ".quote",
    "crates-tokio": "h1",
    "swagger-petstore": ".opblock",
}

CONCURRENT_IDS = {
    "python-asyncio",
    "mdn-fetch",
    "wiki-scraping",
    "books-toscrape",
    "nextjs-docs",
    "react-learn",
    "stripe-pricing",
    "gainflow-pricing",
    "crates-tokio",
    "swagger-petstore",
    "quotes-js",
    "scrapingcourse-js",
}

REUSE_URLS = [
    ("books-toscrape", "https://books.toscrape.com/", "a light in the attic"),
    ("quotes-js", "https://quotes.toscrape.com/js/", "albert einstein"),
    ("gainflow-pricing", "https://gainflow.ai/pricing", "$19"),
    ("react-learn", "https://react.dev/learn", "components"),
    ("todomvc-react", "https://todomvc.com/examples/react/dist/", "todos"),
    ("blood-lang-home", "https://blood-lang.org/", "pre-alpha"),
]


def resolve_binary(prefix: str) -> pathlib.Path:
    matches = sorted(BINS_DIR.glob(f"{prefix}*"))
    if not matches:
        raise FileNotFoundError(
            f"Missing binary matching '{prefix}*' in {BINS_DIR}. Run ./download_bins.sh or set BENCH_BINS_DIR."
        )
    return matches[0]


def find_chrome_headless_shell() -> str | None:
    if sys.platform == "darwin":
        base = pathlib.Path.home() / "Library/Caches/ms-playwright"
    else:
        base = pathlib.Path.home() / ".cache/ms-playwright"
    shells = sorted(
        base.glob("chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell")
    )
    return str(shells[-1]) if shells else None


class EngineHandle:
    """Uniform lifecycle wrapper for each browser engine with root PID for RSS tracking."""

    def __init__(self, name: str, *, port: int | None = None) -> None:
        self.name = name
        self.port = port
        self.pw: Playwright | None = None
        self.browser: Browser | None = None
        self.camoufox_cm: Any = None
        self.proc: subprocess.Popen[bytes] | None = None
        self.root_pid: int | None = None
        self.cdp_url: str | None = None

    async def start(self, *, connect_browser: bool = True) -> None:
        if self.name == "chrome_headless_shell":
            self.pw = await async_playwright().start()
            exec_path = find_chrome_headless_shell()
            before = set(self._find_pids("chrome-headless-shell"))
            self.browser = await self.pw.chromium.launch(
                headless=True, executable_path=exec_path
            )
            after = set(self._find_pids("chrome-headless-shell"))
            new_pids = sorted(after - before)
            self.root_pid = new_pids[0] if new_pids else None
        elif self.name == "camoufox":
            # "camou" matches both names: the project is now called Camoucat.
            before = set(self._find_pids("camou"))
            self.camoufox_cm = AsyncCamoufox(headless=True)
            self.browser = await self.camoufox_cm.__aenter__()
            after = set(self._find_pids("camou"))
            new_pids = sorted(after - before)
            self.root_pid = new_pids[0] if new_pids else None
        elif self.name == "lightpanda":
            port = self.port or 9342
            self.cdp_url = f"http://127.0.0.1:{port}"
            self.pw = await async_playwright().start()
            self.proc = subprocess.Popen(
                [
                    str(resolve_binary("lightpanda")),
                    "serve",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self.root_pid = self.proc.pid
            await asyncio.sleep(1.2)
            if connect_browser:
                self.browser = await self.pw.chromium.connect_over_cdp(self.cdp_url)
        elif self.name == "blood_browser":
            port = self.port or 9343
            self.cdp_url = f"http://127.0.0.1:{port}"
            self.pw = await async_playwright().start()
            self.proc = subprocess.Popen(
                [
                    str(resolve_binary("blood-browser")),
                    "serve",
                    "--cdp",
                    "--host=127.0.0.1",
                    f"--port={port}",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self.root_pid = self.proc.pid
            await asyncio.sleep(1.2)
            if connect_browser:
                self.browser = await self.pw.chromium.connect_over_cdp(self.cdp_url)
        else:
            raise ValueError(f"Unknown engine: {self.name}")
        if self.root_pid is None:
            raise RuntimeError(f"{self.name}: browser process not found, memory would read 0")

    @staticmethod
    def _find_pids(substr: str) -> list[int]:
        try:
            out = subprocess.check_output(["ps", "-axo", "pid=,command="], text=True)
        except Exception:
            return []
        pids: list[int] = []
        for line in out.splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) == 2 and substr in parts[1]:
                try:
                    pids.append(int(parts[0]))
                except ValueError:
                    pass
        return pids

    def memory(self) -> tuple[float, float | None]:
        if self.root_pid is None:
            return 0.0, None
        return tree_memory_mib(self.root_pid)

    async def stop(self) -> None:
        try:
            if self.camoufox_cm is not None:
                await self.camoufox_cm.__aexit__(None, None, None)
            elif self.browser is not None:
                await self.browser.close()
        except Exception:
            pass
        try:
            if self.pw is not None:
                await self.pw.stop()
        except Exception:
            pass
        if self.proc is not None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except Exception:
                self.proc.kill()
        self.browser = None
        self.pw = None
        self.camoufox_cm = None
        self.proc = None
        self.root_pid = None


async def render_page(
    handle: EngineHandle,
    item: dict[str, Any],
    *,
    round_num: int = 1,
    timeout_ms: int = 15000,
    browser_override: Browser | None = None,
) -> tuple[dict[str, Any], str]:
    browser = browser_override or handle.browser
    assert browser is not None
    t0 = time.perf_counter()
    ctx = None
    try:
        ctx = await browser.new_context(viewport={"width": 1280, "height": 720})
        page = await ctx.new_page()
        resp = await page.goto(item["url"], wait_until="load", timeout=timeout_ms)
        status = resp.status if resp is not None else None
        extra_sel = EXTRA_WAIT_SELECTOR.get(item["id"])
        if extra_sel:
            try:
                wait_ms = 11500 if item["id"] == "quotes-js-delayed" else 4000
                await page.wait_for_selector(extra_sel, timeout=wait_ms)
            except Exception:
                pass
        settle = SETTLE_MS.get(item["category"], 500)
        if settle > 0:
            await asyncio.sleep(settle / 1000.0)
        raw_html = await page.content()
        # Clock stops before memory is read, so reading /proc never counts as page time.
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        rss, pss = handle.memory()
        md, plain = extract_md_and_plain(raw_html)
        ok_assert, missing = check_assertions(item, raw_html, md, plain)
        row = {
            "engine": handle.name,
            "round": round_num,
            "id": item["id"],
            "category": item["category"],
            "url": item["url"],
            "status": status,
            "error": None,
            "elapsed_ms": elapsed_ms,
            "settle_ms": settle,
            "rss_mib": rss,
            "pss_mib": pss,
            "html_bytes": len(raw_html.encode("utf-8", errors="ignore")),
            "md_chars": len(md),
            "word_count": len(tokenize_words(md)),
            "assertions_ok": ok_assert,
            "missing_assertions": missing,
        }
        return row, md
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        rss, pss = handle.memory()
        row = {
            "engine": handle.name,
            "round": round_num,
            "id": item["id"],
            "category": item["category"],
            "url": item["url"],
            "status": None,
            "error": f"{type(exc).__name__}: {str(exc)[:220]}",
            "elapsed_ms": elapsed_ms,
            "rss_mib": rss,
            "pss_mib": pss,
            "html_bytes": 0,
            "md_chars": 0,
            "word_count": 0,
            "assertions_ok": False,
            "missing_assertions": item["must_contain"],
        }
        return row, ""
    finally:
        if ctx is not None:
            try:
                await ctx.close()
            except Exception:
                pass


async def run_suite1(engine_name: str, rounds: int) -> list[dict[str, Any]]:
    """Run N independent rounds of 30 URLs, restarting browser between rounds to isolate Suite 1 from leak buildup."""
    rows: list[dict[str, Any]] = []
    raw_md_records: list[dict[str, Any]] = []
    restarts = 0

    for r_idx in range(1, rounds + 1):
        handle = EngineHandle(engine_name)
        await handle.start()
        try:
            for item in CORPUS:
                row, md = await render_page(handle, item, round_num=r_idx)
                if row["error"] and (
                    "TargetClosedError" in row["error"]
                    or "closed" in row["error"].lower()
                    or "disconnected" in row["error"].lower()
                    or "ECONNREFUSED" in row["error"]
                ):
                    restarts += 1
                    row["server_crash_restart"] = True
                    await handle.stop()
                    await asyncio.sleep(0.5)
                    await handle.start()
                rows.append(row)
                raw_md_records.append(
                    {
                        "round": r_idx,
                        "id": item["id"],
                        "assertions_ok": row["assertions_ok"],
                        "md": md,
                    }
                )
                print(
                    f"[S1:{engine_name:21s} r{r_idx}] {row['id']:20s} ok={str(row['assertions_ok']):5s} "
                    f"ms={row['elapsed_ms']:7.1f} rss={row['rss_mib']:6.1f}MiB md={row['md_chars']:6d} "
                    f"{('ERR=' + row['error'][:65]) if row['error'] else ''}"
                )
        finally:
            await handle.stop()
            await asyncio.sleep(0.5)

    with (OUT_DIR / f"suite1_{engine_name}.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (RAW_MD_DIR / f"suite1_{engine_name}.jsonl").open("w", encoding="utf-8") as f:
        for r in raw_md_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    ok_n = sum(1 for r in rows if r["assertions_ok"])
    print(f"[S1:{engine_name}] DONE ({ok_n}/{len(rows)} ok across {rounds} rounds, restarts={restarts})")
    return rows


async def run_suite2a_persistent_tab(engine_name: str, run: int) -> dict[str, Any]:
    """Suite 2A: 30 sequential goto() calls in ONE persistent tab."""
    handle = EngineHandle(engine_name)
    await handle.start()
    samples: list[dict[str, Any]] = []
    baseline_rss, baseline_pss = handle.memory()
    try:
        assert handle.browser is not None
        ctx = await handle.browser.new_context(viewport={"width": 1280, "height": 720})
        page = await ctx.new_page()
        for step in range(1, 31):
            pid, url, needle = REUSE_URLS[(step - 1) % len(REUSE_URLS)]
            t0 = time.perf_counter()
            err = None
            ok = False
            html_len = 0
            try:
                await page.goto(url, wait_until="load", timeout=15000)
                await asyncio.sleep(0.3)
                html = await page.content()
                html_len = len(html)
                ok = needle.lower() in html.lower()
            except Exception as exc:
                err = f"{type(exc).__name__}: {str(exc)[:180]}"
            ms = round((time.perf_counter() - t0) * 1000, 1)
            rss, pss = handle.memory()
            samples.append(
                {
                    "step": step,
                    "id": pid,
                    "ok": ok,
                    "html_len": html_len,
                    "ms": ms,
                    "rss_mib": rss,
                    "pss_mib": pss,
                    "error": err,
                }
            )
            if step in (1, 5, 10, 15, 20, 25, 30) or err or not ok:
                print(
                    f"[S2A:{engine_name:21s}] step={step:2d}/30 id={pid:16s} ok={str(ok):5s} "
                    f"ms={ms:6.1f} rss={rss:6.1f}MiB {('ERR=' + err[:55]) if err else ''}"
                )
            if err and ("closed" in err.lower() or "disconnected" in err.lower()):
                break
        await ctx.close()
    except Exception as exc:
        samples.append({"step": len(samples) + 1, "fatal_error": str(exc)[:200]})
    finally:
        await handle.stop()

    summary = {
        "engine": engine_name,
        "mode": "persistent_tab",
        "run": run,
        "baseline_rss_mib": baseline_rss,
        "baseline_pss_mib": baseline_pss,
        "steps_completed": sum(1 for s in samples if s.get("ok")),
        "steps_attempted": len(samples),
        "rss_step_1": samples[0].get("rss_mib") if samples else None,
        "rss_step_15": samples[14].get("rss_mib") if len(samples) >= 15 else None,
        "rss_step_30": samples[29].get("rss_mib") if len(samples) >= 30 else None,
        "peak_rss_mib": max((s.get("rss_mib") or 0 for s in samples), default=0),
        "peak_pss_mib": max((s["pss_mib"] for s in samples if s.get("pss_mib")), default=None),
        "samples": samples,
    }
    (OUT_DIR / f"suite2a_{engine_name}.r{run}.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


async def run_suite2b_fresh_context(engine_name: str, run: int) -> dict[str, Any]:
    """Suite 2B: 30 sequential navigations closing & recreating context (or CDP session for Lightpanda) each step."""
    use_fresh_cdp = engine_name == "lightpanda"
    handle = EngineHandle(engine_name)
    await handle.start(connect_browser=not use_fresh_cdp)
    samples: list[dict[str, Any]] = []
    baseline_rss, baseline_pss = handle.memory()
    try:
        for step in range(1, 31):
            pid, url, needle = REUSE_URLS[(step - 1) % len(REUSE_URLS)]
            t0 = time.perf_counter()
            err = None
            ok = False
            html_len = 0
            browser = None
            ctx = None
            try:
                if use_fresh_cdp:
                    assert handle.pw is not None and handle.cdp_url is not None
                    browser = await handle.pw.chromium.connect_over_cdp(handle.cdp_url)
                    ctx = await browser.new_context(viewport={"width": 1280, "height": 720})
                else:
                    assert handle.browser is not None
                    ctx = await handle.browser.new_context(viewport={"width": 1280, "height": 720})
                page = await ctx.new_page()
                await page.goto(url, wait_until="load", timeout=15000)
                await asyncio.sleep(0.3)
                html = await page.content()
                html_len = len(html)
                ok = needle.lower() in html.lower()
            except Exception as exc:
                err = f"{type(exc).__name__}: {str(exc)[:180]}"
            finally:
                if ctx is not None:
                    try:
                        await ctx.close()
                    except Exception:
                        pass
                if browser is not None:
                    try:
                        await browser.close()
                    except Exception:
                        pass
            ms = round((time.perf_counter() - t0) * 1000, 1)
            rss, pss = handle.memory()
            samples.append(
                {
                    "step": step,
                    "id": pid,
                    "ok": ok,
                    "html_len": html_len,
                    "ms": ms,
                    "rss_mib": rss,
                    "pss_mib": pss,
                    "error": err,
                }
            )
            if step in (1, 5, 10, 15, 20, 25, 30) or err or not ok:
                print(
                    f"[S2B:{engine_name:21s}] step={step:2d}/30 id={pid:16s} ok={str(ok):5s} "
                    f"ms={ms:6.1f} rss={rss:6.1f}MiB {('ERR=' + err[:55]) if err else ''}"
                )
            if err and ("closed" in err.lower() or "disconnected" in err.lower()):
                break
    finally:
        await handle.stop()

    summary = {
        "engine": engine_name,
        "mode": "fresh_cdp_session" if use_fresh_cdp else "fresh_context",
        "run": run,
        "baseline_rss_mib": baseline_rss,
        "baseline_pss_mib": baseline_pss,
        "steps_completed": sum(1 for s in samples if s.get("ok")),
        "steps_attempted": len(samples),
        "rss_step_1": samples[0].get("rss_mib") if samples else None,
        "rss_step_15": samples[14].get("rss_mib") if len(samples) >= 15 else None,
        "rss_step_30": samples[29].get("rss_mib") if len(samples) >= 30 else None,
        "peak_rss_mib": max((s.get("rss_mib") or 0 for s in samples), default=0),
        "peak_pss_mib": max((s["pss_mib"] for s in samples if s.get("pss_mib")), default=None),
        "samples": samples,
    }
    (OUT_DIR / f"suite2b_{engine_name}.r{run}.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


async def run_suite3_concurrent(engine_name: str, run: int) -> dict[str, Any]:
    """Suite 3: 4 concurrent pages across 12 mixed real URLs."""
    handle = EngineHandle(engine_name)
    await handle.start()
    peak_rss, peak_pss = handle.memory()
    stop_poll = asyncio.Event()

    async def poll_rss() -> None:
        nonlocal peak_rss, peak_pss
        while not stop_poll.is_set():
            # In a thread: reading PSS of a large tree must not stall the page loads.
            rss, pss = await asyncio.to_thread(handle.memory)
            peak_rss = max(peak_rss, rss)
            if pss is not None:
                peak_pss = max(peak_pss or 0, pss)
            await asyncio.sleep(0.15)

    poll_task = asyncio.create_task(poll_rss())
    conc_items = [item for item in CORPUS if item["id"] in CONCURRENT_IDS]
    sem = asyncio.Semaphore(4)

    async def bounded(it: dict[str, Any]) -> dict[str, Any]:
        async with sem:
            row, _ = await render_page(handle, it, timeout_ms=15000)
            return row

    t0 = time.perf_counter()
    try:
        rows = await asyncio.gather(*(bounded(it) for it in conc_items))
    finally:
        wall = round(time.perf_counter() - t0, 3)
        stop_poll.set()
        await poll_task
        await handle.stop()

    summary = {
        "engine": engine_name,
        "concurrency_setup": "4 contexts / 1 browser",
        "pages": len(rows),
        "assertions_ok": sum(1 for r in rows if r["assertions_ok"]),
        "errors": sum(1 for r in rows if r["error"]),
        "sample_error": next((r["error"] for r in rows if r["error"]), None),
        "wall_seconds": wall,
        "pages_per_sec": round(len(rows) / wall, 2) if wall > 0 else 0,
        "peak_rss_mib": peak_rss,
        "peak_pss_mib": peak_pss,
    }
    (OUT_DIR / f"suite3_{engine_name}.r{run}.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(f"[S3:{engine_name:21s}] DONE: {summary}")
    return summary


async def run_suite3_lightpanda_4conn(run: int) -> dict[str, Any]:
    """Suite 3 for Lightpanda using 4 separate CDP connections to 1 lightpanda serve daemon."""
    handle = EngineHandle("lightpanda", port=9345)
    await handle.start(connect_browser=False)
    peak_rss, peak_pss = handle.memory()
    stop_poll = asyncio.Event()

    async def poll_rss() -> None:
        nonlocal peak_rss, peak_pss
        while not stop_poll.is_set():
            # In a thread: reading PSS of a large tree must not stall the page loads.
            rss, pss = await asyncio.to_thread(handle.memory)
            peak_rss = max(peak_rss, rss)
            if pss is not None:
                peak_pss = max(peak_pss or 0, pss)
            await asyncio.sleep(0.15)

    poll_task = asyncio.create_task(poll_rss())
    conc_items = [item for item in CORPUS if item["id"] in CONCURRENT_IDS]
    sem = asyncio.Semaphore(4)

    async def run_one(it: dict[str, Any]) -> dict[str, Any]:
        async with sem:
            assert handle.pw is not None and handle.cdp_url is not None
            b = None
            try:
                b = await handle.pw.chromium.connect_over_cdp(handle.cdp_url)
                row, _ = await render_page(handle, it, timeout_ms=15000, browser_override=b)
                return row
            except Exception as exc:
                return {
                    "engine": "lightpanda_4conn",
                    "id": it["id"],
                    "assertions_ok": False,
                    "error": f"{type(exc).__name__}: {str(exc)[:200]}",
                }
            finally:
                if b is not None:
                    try:
                        await b.close()
                    except Exception:
                        pass

    t0 = time.perf_counter()
    try:
        rows = await asyncio.gather(*(run_one(it) for it in conc_items))
    finally:
        wall = round(time.perf_counter() - t0, 3)
        stop_poll.set()
        await poll_task
        await handle.stop()

    summary = {
        "engine": "lightpanda_4conn",
        "concurrency_setup": "4 CDP connections / 1 server",
        "pages": len(rows),
        "assertions_ok": sum(1 for r in rows if r["assertions_ok"]),
        "errors": sum(1 for r in rows if r["error"]),
        "sample_error": next((r["error"] for r in rows if r["error"]), None),
        "wall_seconds": wall,
        "pages_per_sec": round(len(rows) / wall, 2) if wall > 0 else 0,
        "peak_rss_mib": peak_rss,
        "peak_pss_mib": peak_pss,
    }
    (OUT_DIR / f"suite3_lightpanda_4conn.r{run}.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(f"[S3:lightpanda_4conn    ] DONE: {summary}")
    return summary


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--suites", default="1,2a,2b,3")
    parser.add_argument(
        "engines",
        nargs="*",
        default=["chrome_headless_shell", "lightpanda", "blood_browser", "camoufox"],
    )
    args = parser.parse_args()
    suites = {s.strip().lower() for s in args.suites.split(",") if s.strip()}

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_MD_DIR.mkdir(parents=True, exist_ok=True)

    for eng in args.engines:
        print(f"\n==================== {eng} ====================")
        if "1" in suites:
            await run_suite1(eng, args.rounds)
        for run in range(1, args.rounds + 1):
            if "2a" in suites:
                await run_suite2a_persistent_tab(eng, run)
            if "2b" in suites:
                await run_suite2b_fresh_context(eng, run)
            if "3" in suites:
                await run_suite3_concurrent(eng, run)
                if eng == "lightpanda":
                    await run_suite3_lightpanda_4conn(run)


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUNBUFFERED", "1")
    asyncio.run(main())
