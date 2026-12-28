"""Analyze Suites 1 (multi-round), 2A, 2B, and 3 and emit results/summary.json."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import statistics
from typing import Any

from extract import tokenize_words

ROOT = pathlib.Path(__file__).resolve().parent
RES = ROOT / "results"
RAW_MD = RES / "raw_md"
CORPUS = json.loads((ROOT / "corpus.json").read_text(encoding="utf-8"))
BINS_DIR = pathlib.Path(os.environ.get("BENCH_BINS_DIR", str(ROOT / "bins")))

ENGINES = [
    "http_curl_cffi",
    "lightpanda",
    "chrome_headless_shell",
    "blood_browser",
    "camoufox",
]
BROWSERS = [e for e in ENGINES if e != "http_curl_cffi"]


def pctile(vals: list[float], p: float) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    idx = (len(s) - 1) * (p / 100.0)
    lo = int(idx)
    hi = min(lo + 1, len(s) - 1)
    frac = idx - lo
    return round(s[lo] + (s[hi] - s[lo]) * frac, 1)


def sha256_file(path: pathlib.Path) -> str | None:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: pathlib.Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_json(path: pathlib.Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    # Build Chrome ground-truth token sets per (round, id) and merged per id
    chrome_raw = load_jsonl(RAW_MD / "suite1_chrome_headless_shell.jsonl")
    gt_tokens_by_id: dict[str, set[str]] = {}
    for rec in chrome_raw:
        if rec.get("assertions_ok") and rec.get("md"):
            # Use round 1 (or first passing round) as canonical reference for this URL
            gt_tokens_by_id.setdefault(rec["id"], tokenize_words(rec["md"]))

    suite1_summary: dict[str, Any] = {}
    per_url_medians: dict[str, dict[str, Any]] = {}

    for eng in ENGINES:
        rows = load_jsonl(RES / f"suite1_{eng}.jsonl")
        raw_rows = load_jsonl(RAW_MD / f"suite1_{eng}.jsonl")
        raw_by_key = {(r["round"], r["id"]): r.get("md", "") for r in raw_rows}
        if not rows:
            continue

        rounds = sorted({int(r.get("round", 1)) for r in rows})
        recalls: list[float] = []
        enriched_rows: list[dict[str, Any]] = []

        by_url: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            md = raw_by_key.get((int(r.get("round", 1)), r["id"]), "")
            gt = gt_tokens_by_id.get(r["id"])
            rec_val: float | None = None
            if r["assertions_ok"] and gt:
                if eng == "chrome_headless_shell":
                    rec_val = 1.0
                else:
                    toks = tokenize_words(md)
                    rec_val = round(len(gt & toks) / max(len(gt), 1), 3)
                recalls.append(rec_val)
            r_copy = dict(r)
            r_copy["recall_vs_chrome"] = rec_val
            enriched_rows.append(r_copy)
            by_url.setdefault(r["id"], []).append(r_copy)

        # Rewrite clean metric-only jsonl with recall_vs_chrome included
        with (RES / f"suite1_{eng}.jsonl").open("w", encoding="utf-8") as f:
            for r in enriched_rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

        passing_runs = [r for r in enriched_rows if r["assertions_ok"]]
        all_pass_ms = [float(r["elapsed_ms"]) for r in passing_runs]

        # Per-URL 3-round summary
        url_med_ms: list[float] = []
        url_passes_majority = 0
        url_passes_all = 0
        deterministic_failures: list[str] = []
        by_cat_runs: dict[str, dict[str, int]] = {}
        by_cat_urls: dict[str, dict[str, int]] = {}

        for item in CORPUS:
            uid = item["id"]
            cat = item["category"]
            urows = by_url.get(uid, [])
            ok_u = [r for r in urows if r["assertions_ok"]]
            by_cat_runs.setdefault(cat, {"ok": 0, "total": 0})
            by_cat_runs[cat]["ok"] += len(ok_u)
            by_cat_runs[cat]["total"] += len(urows)
            by_cat_urls.setdefault(cat, {"ok": 0, "total": 0})
            by_cat_urls[cat]["total"] += 1

            majority_ok = len(ok_u) >= (len(urows) // 2 + 1) if urows else False
            if majority_ok:
                url_passes_majority += 1
                by_cat_urls[cat]["ok"] += 1
            if urows and len(ok_u) == len(urows):
                url_passes_all += 1
            if urows and len(ok_u) == 0:
                deterministic_failures.append(uid)

            med_ms = round(statistics.median([float(r["elapsed_ms"]) for r in ok_u]), 1) if ok_u else None
            if med_ms is not None:
                url_med_ms.append(med_ms)

            per_url_medians.setdefault(uid, {"category": cat, "url": item["url"], "engines": {}})
            per_url_medians[uid]["engines"][eng] = {
                "passed_rounds": len(ok_u),
                "total_rounds": len(urows),
                "median_ms": med_ms,
                "median_recall": (
                    round(statistics.median([r["recall_vs_chrome"] for r in ok_u if r["recall_vs_chrome"] is not None]), 3)
                    if any(r["recall_vs_chrome"] is not None for r in ok_u)
                    else None
                ),
            }

        rss_vals = [float(r["rss_mib"]) for r in enriched_rows if r.get("rss_mib")]
        suite1_summary[eng] = {
            "rounds": len(rounds),
            "total_runs": len(enriched_rows),
            "runs_passed": len(passing_runs),
            "runs_pass_rate": round(len(passing_runs) / max(len(enriched_rows), 1), 4),
            "urls_total": len(CORPUS),
            "urls_passed_majority": url_passes_majority,
            "urls_passed_all_rounds": url_passes_all,
            "deterministic_failures": deterministic_failures,
            "errors": sum(1 for r in enriched_rows if r.get("error")),
            "by_category_runs": by_cat_runs,
            "by_category_urls": by_cat_urls,
            "p50_ms_all_runs": pctile(all_pass_ms, 50),
            "p95_ms_all_runs": pctile(all_pass_ms, 95),
            "p50_ms_url_medians": pctile(url_med_ms, 50),
            "p95_ms_url_medians": pctile(url_med_ms, 95),
            "median_recall_vs_chrome": round(statistics.median(recalls), 3) if recalls else None,
            "p10_recall_vs_chrome": pctile(recalls, 10) if recalls else None,
            "peak_rss_mib": max(rss_vals) if rss_vals else None,
        }

    suite2a: dict[str, Any] = {}
    suite2b: dict[str, Any] = {}
    for eng in BROWSERS:
        d2a = load_json(RES / f"suite2a_{eng}.json")
        if d2a:
            suite2a[eng] = {
                "mode": d2a["mode"],
                "baseline_rss_mib": d2a["baseline_rss_mib"],
                "steps_completed": d2a["steps_completed"],
                "steps_attempted": d2a["steps_attempted"],
                "rss_step_1": d2a["rss_step_1"],
                "rss_step_15": d2a["rss_step_15"],
                "rss_step_30": d2a["rss_step_30"],
                "peak_rss_mib": d2a["peak_rss_mib"],
                "rss_series": [
                    {
                        "step": s["step"],
                        "id": s.get("id"),
                        "ok": bool(s.get("ok")),
                        "ms": s.get("ms"),
                        "rss_mib": s.get("rss_mib"),
                    }
                    for s in d2a.get("samples", [])
                    if "step" in s and "rss_mib" in s
                ],
            }
        d2b = load_json(RES / f"suite2b_{eng}.json")
        if d2b:
            suite2b[eng] = {
                "mode": d2b["mode"],
                "baseline_rss_mib": d2b["baseline_rss_mib"],
                "steps_completed": d2b["steps_completed"],
                "steps_attempted": d2b["steps_attempted"],
                "rss_step_1": d2b["rss_step_1"],
                "rss_step_15": d2b["rss_step_15"],
                "rss_step_30": d2b["rss_step_30"],
                "peak_rss_mib": d2b["peak_rss_mib"],
                "rss_series": [
                    {
                        "step": s["step"],
                        "id": s.get("id"),
                        "ok": bool(s.get("ok")),
                        "ms": s.get("ms"),
                        "rss_mib": s.get("rss_mib"),
                    }
                    for s in d2b.get("samples", [])
                    if "step" in s and "rss_mib" in s
                ],
            }

    suite3: dict[str, Any] = {}
    for key in [
        "http_curl_cffi",
        "chrome_headless_shell",
        "lightpanda",
        "lightpanda_4conn",
        "blood_browser",
        "camoufox",
    ]:
        d3 = load_json(RES / f"suite3_{key}.json")
        if d3:
            suite3[key] = d3

    blood_bin = next(iter(sorted(BINS_DIR.glob("blood-browser*"))), None)
    lp_bin = next(iter(sorted(BINS_DIR.glob("lightpanda*"))), None)

    summary = {
        "run_date": "2026-12-28",
        "host": load_json(RES / "host_info.json") or {},
        "extractor": {
            "parser": "selectolax 1.0.2 (Lexbor)",
            "markdown": "html-to-markdown 3.24.0 (Rust)",
        },
        "binaries": {
            "blood_browser": {
                "version": "0.1.12",
                "size_bytes": blood_bin.stat().st_size if blood_bin and blood_bin.exists() else None,
                "sha256": sha256_file(blood_bin) if blood_bin else None,
            },
            "lightpanda": {
                "version": "1.0.11",
                "size_bytes": lp_bin.stat().st_size if lp_bin and lp_bin.exists() else None,
                "sha256": sha256_file(lp_bin) if lp_bin else None,
            },
            "chrome_headless_shell": {"version": "chromium_headless_shell-1255"},
            "camoufox": {"version": "0.5"},
            "http_curl_cffi": {"version": "curl_cffi 0.17.0"},
        },
        "corpus": {
            "total_urls": len(CORPUS),
            "categories": {
                "static_docs": sum(1 for c in CORPUS if c["category"] == "static_docs"),
                "modern_web": sum(1 for c in CORPUS if c["category"] == "modern_web"),
                "csr_spa": sum(1 for c in CORPUS if c["category"] == "csr_spa"),
            },
        },
        "suite1": suite1_summary,
        "suite2a_persistent_tab": suite2a,
        "suite2b_fresh_context": suite2b,
        "suite3_concurrent": suite3,
        "per_url": per_url_medians,
    }

    (RES / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Wrote", RES / "summary.json")
    for eng, s in suite1_summary.items():
        print(
            f"  S1 {eng:21s}: runs={s['runs_passed']:2d}/{s['total_runs']} "
            f"urls={s['urls_passed_majority']:2d}/30 "
            f"p50={s['p50_ms_url_medians']}ms p95={s['p95_ms_url_medians']}ms "
            f"recall={s['median_recall_vs_chrome']} rss={s['peak_rss_mib']}MiB "
            f"det_fail={s['deterministic_failures']}"
        )


if __name__ == "__main__":
    main()
