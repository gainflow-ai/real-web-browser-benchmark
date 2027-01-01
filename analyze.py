"""Analyze Suites 1, 2A, 2B and 3 and write summary.json to results/ (or $BENCH_OUT_DIR)."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import statistics
from typing import Any

import playwright

from extract import tokenize_words
from host import OUT_DIR as RES

ROOT = pathlib.Path(__file__).resolve().parent
RAW_MD = RES / "raw_md"
CORPUS = json.loads((ROOT / "corpus.json").read_text(encoding="utf-8"))
BINS_DIR = pathlib.Path(os.environ.get("BENCH_BINS_DIR", str(ROOT / "bins")))

ENGINES = [
    "http_curl_cffi",
    "lightpanda",
    "moli",
    "obscura",
    "chrome_headless_shell",
    "blood_browser",
    "kitesurf",
    "camoufox",
]
BROWSERS = [e for e in ENGINES if e != "http_curl_cffi"]
KITESURF_IMAGE = os.environ.get("KITESURF_IMAGE", "ghcr.io/cloudflare/kitesurf:2026.12.7")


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


# Fixed sleep after load in run_browsers.py, for result files without settle_ms.
SETTLE_MS = {"static_docs": 0, "modern_web": 500, "csr_spa": 2000}


def net_ms(row: dict[str, Any]) -> float:
    """Page time without the scripted sleep. Plain HTTP never sleeps."""
    if row["engine"] == "http_curl_cffi":
        return float(row["elapsed_ms"])
    return float(row["elapsed_ms"]) - row.get("settle_ms", SETTLE_MS[row["category"]])


def median_or_none(vals: list[float]) -> float | None:
    return round(statistics.median(vals), 1) if vals else None


def load_runs(stem: str) -> list[dict[str, Any]]:
    """Every run of a suite, or the single unnumbered file of older results."""
    paths = sorted(RES.glob(f"{stem}.r*.json")) or [RES / f"{stem}.json"]
    return [d for p in paths if (d := load_json(p))]


def middle_run(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """The run with the median peak memory (PSS where recorded), shown in charts.
    All runs are listed too."""
    return sorted(runs, key=lambda r: r.get("peak_pss_mib") or r["peak_rss_mib"])[
        (len(runs) - 1) // 2
    ]


def memory_suite(stem: str) -> dict[str, Any] | None:
    runs = load_runs(stem)
    if not runs:
        return None
    d = middle_run(runs)
    return {
        "mode": d["mode"],
        "baseline_rss_mib": d["baseline_rss_mib"],
        "baseline_pss_mib": d.get("baseline_pss_mib"),
        "steps_completed": d["steps_completed"],
        "steps_attempted": d["steps_attempted"],
        "rss_step_1": d["rss_step_1"],
        "rss_step_15": d["rss_step_15"],
        "rss_step_30": d["rss_step_30"],
        "peak_rss_mib": d["peak_rss_mib"],
        "peak_pss_mib": d.get("peak_pss_mib"),
        "runs": [
            {
                "steps_completed": r["steps_completed"],
                "rss_step_30": r["rss_step_30"],
                "peak_rss_mib": r["peak_rss_mib"],
                "peak_pss_mib": r.get("peak_pss_mib"),
                "failed": [s["id"] for s in r["samples"] if "id" in s and not s["ok"]],
            }
            for r in runs
        ],
        "rss_series": [
            {k: s.get(k) for k in ("step", "id", "ok", "ms", "rss_mib", "pss_mib")}
            for s in d["samples"]
            if "rss_mib" in s
        ],
    }


def chrome_headless_shell_info() -> dict[str, str]:
    """Chrome build that the installed Playwright drives, read from its browsers.json."""
    spec = pathlib.Path(playwright.__file__).parent / "driver" / "package" / "browsers.json"
    for entry in json.loads(spec.read_text(encoding="utf-8"))["browsers"]:
        if entry["name"] == "chromium-headless-shell":
            return {
                "version": f"chromium_headless_shell-{entry['revision']}",
                "browser_version": entry.get("browserVersion", ""),
            }
    raise RuntimeError("chromium-headless-shell is missing from Playwright's browsers.json")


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
            if r["assertions_ok"] and gt and (eng == "chrome_headless_shell" or raw_rows):
                if eng == "chrome_headless_shell":
                    rec_val = 1.0
                else:
                    toks = tokenize_words(md)
                    rec_val = round(len(gt & toks) / max(len(gt), 1), 3)
                recalls.append(rec_val)
            elif r["assertions_ok"] and not raw_rows and r.get("recall_vs_chrome") is not None:
                rec_val = r["recall_vs_chrome"]  # published results carry no page text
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
                "median_net_ms": median_or_none([net_ms(r) for r in ok_u]),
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
            "peak_pss_mib": max((r["pss_mib"] for r in enriched_rows if r.get("pss_mib")), default=None),
        }

    # Same pages for every engine: the ones plain HTTP passed, without the sleep.
    http_pages = [
        u["engines"]
        for u in per_url_medians.values()
        if u["engines"].get("http_curl_cffi", {}).get("median_ms") is not None
    ]
    for eng, entry in suite1_summary.items():
        entry["http_pages_net_p50_ms"] = median_or_none(
            [e[eng]["median_net_ms"] for e in http_pages if eng in e and e[eng]["median_net_ms"] is not None]
        )

    suite2a: dict[str, Any] = {}
    suite2b: dict[str, Any] = {}
    for eng in BROWSERS:
        if d2a := memory_suite(f"suite2a_{eng}"):
            suite2a[eng] = d2a
        if d2b := memory_suite(f"suite2b_{eng}"):
            suite2b[eng] = d2b

    suite3: dict[str, Any] = {}
    for key in [
        "http_curl_cffi",
        "chrome_headless_shell",
        "lightpanda",
        "lightpanda_4conn",
        "moli",
        "obscura",
        "blood_browser",
        "kitesurf",
        "kitesurf_4conn",
        "camoufox",
    ]:
        if runs := load_runs(f"suite3_{key}"):
            suite3[key] = {
                **middle_run(runs),
                "runs": [
                    {k: r.get(k) for k in ("assertions_ok", "wall_seconds", "peak_rss_mib", "peak_pss_mib")}
                    for r in runs
                ],
            }

    blood_bin = next(iter(sorted(BINS_DIR.glob("blood-browser*"))), None)
    lp_bin = next(iter(sorted(BINS_DIR.glob("lightpanda*"))), None)
    moli_bin = BINS_DIR / "moli" if (BINS_DIR / "moli").is_file() else None
    obscura_bin = BINS_DIR / "obscura" if (BINS_DIR / "obscura").is_file() else None

    kitesurf_digest = None
    try:
        import subprocess
        out = subprocess.check_output(
            ["docker", "image", "inspect", "--format", "{{index .RepoDigests 0}}", KITESURF_IMAGE],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        if out:
            kitesurf_digest = out
    except Exception:
        pass

    host = load_json(RES / "host_info.json") or {}
    packages = host.get("packages", {})
    previous = load_json(RES / "summary.json") or {}
    summary = {
        "run_date": host.get("run_utc", "")[:10],
        "host": host,
        "extractor": {
            "parser": f"selectolax {packages.get('selectolax', '1.0.2')} (Lexbor)",
            "markdown": f"html-to-markdown {packages.get('html-to-markdown', '3.24.0')} (Rust)",
        },
        "binaries": {
            "blood_browser": {
                "version": "0.1.14",
                "size_bytes": blood_bin.stat().st_size if blood_bin and blood_bin.exists() else None,
                "sha256": sha256_file(blood_bin) if blood_bin else None,
            },
            "lightpanda": {
                "version": "1.0.12",
                "size_bytes": lp_bin.stat().st_size if lp_bin and lp_bin.exists() else None,
                "sha256": sha256_file(lp_bin) if lp_bin else None,
            },
            "moli": {
                "version": "1.1.39",
                "size_bytes": moli_bin.stat().st_size if moli_bin and moli_bin.exists() else None,
                "sha256": sha256_file(moli_bin) if moli_bin else None,
            },
            "obscura": {
                "version": "0.3.0",
                "size_bytes": obscura_bin.stat().st_size if obscura_bin and obscura_bin.exists() else None,
                "sha256": sha256_file(obscura_bin) if obscura_bin else None,
            },
            "kitesurf": {
                "version": KITESURF_IMAGE.rsplit(":", 1)[-1],
                "image": KITESURF_IMAGE,
                "repo_digest": kitesurf_digest,
            },
            "chrome_headless_shell": chrome_headless_shell_info(),
            "camoufox": {"version": packages.get("camoufox", "0.5")},
            "http_curl_cffi": {"version": f"curl_cffi {packages.get('curl_cffi', '0.18.0')}"},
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

    if blood_bin is None and previous:
        summary["binaries"] = previous["binaries"]  # re-analysis without the binaries
    (RES / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Wrote", RES / "summary.json")
    for eng, s in suite1_summary.items():
        print(
            f"  S1 {eng:21s}: runs={s['runs_passed']:2d}/{s['total_runs']} "
            f"urls={s['urls_passed_majority']:2d}/30 "
            f"p50={s['p50_ms_url_medians']}ms same_pages_net={s['http_pages_net_p50_ms']}ms p95={s['p95_ms_url_medians']}ms "
            f"recall={s['median_recall_vs_chrome']} rss={s['peak_rss_mib']}MiB "
            f"det_fail={s['deterministic_failures']}"
        )


if __name__ == "__main__":
    main()
