"""Run Suite 1 (N rounds of 30 pages) and Suite 3 (4x concurrent) for plain HTTP."""

from __future__ import annotations

import argparse
import asyncio
import json
import pathlib
import platform
import resource
import sys
import time
from typing import Any

from curl_cffi.requests import AsyncSession

from extract import check_assertions, extract_md_and_plain, tokenize_words

ROOT = pathlib.Path(__file__).resolve().parent
OUT_DIR = ROOT / "results"
RAW_MD_DIR = OUT_DIR / "raw_md"
CORPUS = json.loads((ROOT / "corpus.json").read_text(encoding="utf-8"))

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


def self_max_rss_mib() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports ru_maxrss in bytes; Linux reports kilobytes.
    if sys.platform == "darwin":
        return round(usage / (1024 * 1024), 1)
    return round(usage / 1024.0, 1)


async def fetch_one(
    session: AsyncSession, item: dict[str, Any], *, round_num: int
) -> tuple[dict[str, Any], str]:
    t0 = time.perf_counter()
    try:
        resp = await session.get(item["url"], timeout=15, allow_redirects=True)
        raw_html = resp.text or ""
        md, plain = extract_md_and_plain(raw_html)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        ok_assert, missing = check_assertions(item, raw_html, md, plain)
        row = {
            "engine": "http_curl_cffi",
            "round": round_num,
            "id": item["id"],
            "category": item["category"],
            "url": item["url"],
            "status": resp.status_code,
            "error": None,
            "elapsed_ms": elapsed_ms,
            "rss_mib": self_max_rss_mib(),
            "html_bytes": len(raw_html.encode("utf-8", errors="ignore")),
            "md_chars": len(md),
            "word_count": len(tokenize_words(md)),
            "assertions_ok": resp.status_code == 200 and ok_assert,
            "missing_assertions": missing,
        }
        return row, md
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        row = {
            "engine": "http_curl_cffi",
            "round": round_num,
            "id": item["id"],
            "category": item["category"],
            "url": item["url"],
            "status": None,
            "error": f"{type(exc).__name__}: {str(exc)[:180]}",
            "elapsed_ms": elapsed_ms,
            "rss_mib": self_max_rss_mib(),
            "html_bytes": 0,
            "md_chars": 0,
            "word_count": 0,
            "assertions_ok": False,
            "missing_assertions": item["must_contain"],
        }
        return row, ""


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=3)
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_MD_DIR.mkdir(parents=True, exist_ok=True)

    host_info = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "rounds": args.rounds,
        "run_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    (OUT_DIR / "host_info.json").write_text(
        json.dumps(host_info, indent=2), encoding="utf-8"
    )

    s1_rows: list[dict[str, Any]] = []
    raw_md_records: list[dict[str, Any]] = []

    for r_idx in range(1, args.rounds + 1):
        async with AsyncSession(impersonate="chrome") as session:
            for item in CORPUS:
                row, md = await fetch_one(session, item, round_num=r_idx)
                s1_rows.append(row)
                raw_md_records.append(
                    {"round": r_idx, "id": item["id"], "assertions_ok": row["assertions_ok"], "md": md}
                )
                print(
                    f"[HTTP S1 r{r_idx}] {row['id']:20s} status={str(row['status']):4s} "
                    f"ok={str(row['assertions_ok']):5s} ms={row['elapsed_ms']:6.1f} "
                    f"md={row['md_chars']:6d}"
                )

    with (OUT_DIR / "suite1_http_curl_cffi.jsonl").open("w", encoding="utf-8") as f:
        for r in s1_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (RAW_MD_DIR / "suite1_http_curl_cffi.jsonl").open("w", encoding="utf-8") as f:
        for r in raw_md_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Suite 3: 4x concurrent across 12 mixed pages
    conc_items = [item for item in CORPUS if item["id"] in CONCURRENT_IDS]
    sem = asyncio.Semaphore(4)
    async with AsyncSession(impersonate="chrome") as session:
        async def bounded(it: dict[str, Any]) -> dict[str, Any]:
            async with sem:
                row, _ = await fetch_one(session, it, round_num=1)
                return row

        t0 = time.perf_counter()
        c_rows = await asyncio.gather(*(bounded(it) for it in conc_items))
        wall = round(time.perf_counter() - t0, 3)

    s3 = {
        "engine": "http_curl_cffi",
        "concurrency_setup": "4 async HTTP requests",
        "pages": len(c_rows),
        "assertions_ok": sum(1 for r in c_rows if r["assertions_ok"]),
        "errors": sum(1 for r in c_rows if r["error"]),
        "wall_seconds": wall,
        "pages_per_sec": round(len(c_rows) / wall, 2) if wall > 0 else 0,
        "peak_rss_mib": self_max_rss_mib(),
    }
    (OUT_DIR / "suite3_http_curl_cffi.json").write_text(
        json.dumps(s3, indent=2), encoding="utf-8"
    )
    ok_total = sum(1 for r in s1_rows if r["assertions_ok"])
    print(f"[HTTP S1] DONE: {ok_total}/{len(s1_rows)} passed across {args.rounds} rounds")
    print(f"[HTTP S3] DONE: {s3}")


if __name__ == "__main__":
    asyncio.run(main())
