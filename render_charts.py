"""Render 3 publication-grade 2x Retina PNG charts from results/summary.json."""

from __future__ import annotations

import asyncio
import base64
import json
import math
import os
import pathlib
import sys
from typing import Any

from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent
RES = ROOT / "results"
CHARTS = ROOT / "charts"
FONT_DIR = pathlib.Path(os.environ.get("CHART_FONT_DIR", ""))


def find_chrome_headless_shell() -> str | None:
    if sys.platform == "darwin":
        base = pathlib.Path.home() / "Library/Caches/ms-playwright"
    else:
        base = pathlib.Path.home() / ".cache/ms-playwright"
    shells = sorted(
        base.glob("chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell")
    )
    return str(shells[-1]) if shells else None


def font_face_css() -> str:
    if not FONT_DIR or not FONT_DIR.is_dir():
        return ""
    rules: list[str] = []
    mapping = [
        ("Sentient", 400, "sentient-400.woff2"),
        ("Sentient", 500, "sentient-500.woff2"),
        ("Switzer", 400, "switzer-400.woff2"),
        ("Switzer", 500, "switzer-500.woff2"),
        ("Switzer", 600, "switzer-600.woff2"),
    ]
    for family, weight, fname in mapping:
        fp = FONT_DIR / fname
        if fp.exists():
            b64 = base64.b64encode(fp.read_bytes()).decode("ascii")
            rules.append(
                f"@font-face {{ font-family: '{family}'; font-weight: {weight}; "
                f"font-style: normal; src: url('data:font/woff2;base64,{b64}') format('woff2'); }}"
            )
    return "\n".join(rules)


BASE_CSS = """
:root {
  --paper: #f5f2eb;
  --surface: #ffffff;
  --ink: #1a1916;
  --muted: rgba(26, 25, 22, 0.62);
  --faint: rgba(26, 25, 22, 0.42);
  --line: rgba(26, 25, 22, 0.12);
  --sunken: rgba(26, 25, 22, 0.05);
  --accent: #1f2bff;
  --danger: #d9372b;
  --serif: 'Sentient', Georgia, serif;
  --sans: 'Switzer', -apple-system, BlinkMacSystemFont, 'Inter', sans-serif;
  --mono: ui-monospace, 'SFMono-Regular', Menlo, Monaco, Consolas, monospace;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  width: 1200px;
  height: 675px;
  background: var(--paper);
  color: var(--ink);
  font-family: var(--sans);
  -webkit-font-smoothing: antialiased;
  padding: 36px 44px 30px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.eyebrow {
  font: 500 12px/1.2 var(--mono);
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--muted);
  margin-bottom: 8px;
}
h1 {
  font: 400 32px/1.12 var(--serif);
  letter-spacing: -0.015em;
  color: var(--ink);
  margin-bottom: 6px;
}
.sub {
  font: 400 15px/1.4 var(--sans);
  color: var(--muted);
}
.card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 22px 26px;
}
.footer {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 24px;
  font: 400 12px/1.35 var(--mono);
  color: var(--muted);
}
.footer span:last-child {
  white-space: nowrap;
  flex-shrink: 0;
}
.footer b { color: var(--ink); font-weight: 500; }
"""


def build_ram_chart_html(summary: dict[str, Any]) -> str:
    s2a = summary["suite2a_persistent_tab"]
    s2b = summary["suite2b_fresh_context"]
    cam_a = s2a.get("camoufox", {})
    cam_b = s2b.get("camoufox", {})

    engines = [
        ("blood_browser", "Blood Browser 0.1.12", "#d9372b", "", 2.8),
        ("chrome_headless_shell", "Chrome Headless Shell", "#1a1916", "6 4", 2.1),
        ("lightpanda", "Lightpanda 1.0.11", "#1f2bff", "", 2.8),
    ]

    max_y_val = 500.0
    for suite in (s2a, s2b):
        for ek, _, _, _, _ in engines:
            d = suite.get(ek)
            if d:
                max_y_val = max(max_y_val, float(d.get("peak_rss_mib") or 0))
    y_max = int(math.ceil(max_y_val / 100.0) * 100)
    y_ticks = [int(y_max * i / 4) for i in range(5)]

    def render_panel(suite: dict[str, Any], title: str, subtitle: str) -> str:
        w, h = 512, 336
        pad_l, pad_r, pad_t, pad_b = 44, 120, 14, 44
        pw = w - pad_l - pad_r
        ph = h - pad_t - pad_b

        def sx(step: int) -> float:
            return pad_l + (step / 30.0) * pw

        def sy(val: float) -> float:
            return pad_t + ph - (min(val, y_max) / y_max) * ph

        grid_lines = []
        for yt in y_ticks:
            yy = sy(yt)
            grid_lines.append(
                f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w - pad_r}" y2="{yy:.1f}" '
                f'stroke="rgba(26,25,22,0.10)" stroke-width="1" />'
                f'<text x="{pad_l - 8}" y="{yy + 4:.1f}" text-anchor="end" '
                f'fill="rgba(26,25,22,0.55)" font-family="ui-monospace,Menlo,monospace" font-size="11">{yt}</text>'
            )
        for xt in (0, 5, 10, 15, 20, 25, 30):
            xx = sx(xt)
            grid_lines.append(
                f'<text x="{xx:.1f}" y="{h - 22}" text-anchor="middle" '
                f'fill="rgba(26,25,22,0.55)" font-family="ui-monospace,Menlo,monospace" font-size="11">{xt}</text>'
            )

        paths = []
        markers = []
        end_labels: list[tuple[float, float, str, str]] = []
        for ek, label, color, dash, sw in engines:
            d = suite.get(ek)
            if not d:
                continue
            pts = [(0, float(d.get("baseline_rss_mib") or 0))]
            for s in d.get("rss_series", []):
                pts.append((int(s["step"]), float(s["rss_mib"])))
            d_attr = " ".join(
                f"{'M' if i == 0 else 'L'} {sx(st):.1f} {sy(val):.1f}"
                for i, (st, val) in enumerate(pts)
            )
            dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
            paths.append(
                f'<path d="{d_attr}" fill="none" stroke="{color}" stroke-width="{sw}" '
                f'stroke-linejoin="round" stroke-linecap="round"{dash_attr} />'
            )
            for s in d.get("rss_series", []):
                if not s.get("ok"):
                    cx, cy = sx(int(s["step"])), sy(float(s["rss_mib"]))
                    markers.append(
                        f'<g transform="translate({cx:.1f},{cy:.1f})">'
                        f'<line x1="-4" y1="-4" x2="4" y2="4" stroke="{color}" stroke-width="2" />'
                        f'<line x1="4" y1="-4" x2="-4" y2="4" stroke="{color}" stroke-width="2" />'
                        f"</g>"
                    )
            _, last_val = pts[-1]
            completed = d.get("steps_completed", 0)
            attempted = d.get("steps_attempted", 30)
            end_labels.append((sy(last_val), sy(last_val), color, f"{round(last_val)} MiB ({completed}/{attempted})"))

        # Space out right-margin callouts cleanly with zero overlap
        end_labels.sort(key=lambda x: x[0])
        placed: list[tuple[float, float, str, str]] = []
        for raw_y, adj_y, color, txt in end_labels:
            if placed and adj_y - placed[-1][1] < 18:
                adj_y = placed[-1][1] + 18
            placed.append((raw_y, adj_y, color, txt))
        label_svg = []
        x_end = w - pad_r
        for raw_y, adj_y, color, txt in placed:
            label_svg.append(
                f'<line x1="{x_end + 2:.1f}" y1="{raw_y:.1f}" x2="{x_end + 8:.1f}" y2="{adj_y:.1f}" '
                f'stroke="{color}" stroke-width="1.2" opacity="0.6" />'
                f'<text x="{x_end + 11:.1f}" y="{adj_y + 4:.1f}" text-anchor="start" '
                f'fill="{color}" font-family="ui-monospace,Menlo,monospace" font-size="11" font-weight="600">{txt}</text>'
            )

        return f"""
        <div class="panel">
          <div class="panel-head">
            <div class="panel-title">{title}</div>
            <div class="panel-sub">{subtitle}</div>
          </div>
          <svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" xmlns="http://www.w3.org/2000/svg">
            {"".join(grid_lines)}
            {"".join(paths)}
            {"".join(markers)}
            {"".join(label_svg)}
            <text x="{pad_l + pw / 2:.1f}" y="{h - 5}" text-anchor="middle" fill="rgba(26,25,22,0.50)" font-family="ui-monospace,Menlo,monospace" font-size="10.5">Navigation step (6 live pages × 5 cycles)</text>
          </svg>
        </div>
        """

    cam_note = ""
    if cam_a or cam_b:
        a_str = f"{round(cam_a.get('baseline_rss_mib', 0))} to {round(cam_a.get('rss_step_30') or 0)} MiB ({cam_a.get('steps_completed', 0)}/30)" if cam_a else "n/a"
        b_str = f"{round(cam_b.get('baseline_rss_mib', 0))} to {round(cam_b.get('rss_step_30') or 0)} MiB ({cam_b.get('steps_completed', 0)}/30)" if cam_b else "n/a"
        cam_note = f"Camoufox 0.5 (off y-axis scale): persistent tab {a_str}; fresh context {b_str}."

    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    {font_face_css()}
    {BASE_CSS}
    .legend {{
      display: flex; gap: 22px; align-items: center; margin-bottom: 14px;
      font: 500 13px/1 var(--sans);
    }}
    .leg-item {{ display: inline-flex; align-items: center; gap: 8px; }}
    .swatch {{ width: 18px; height: 3px; border-radius: 2px; display: inline-block; }}
    .swatch.dash {{ background: repeating-linear-gradient(90deg, #1a1916 0 6px, transparent 6px 10px); height: 2px; }}
    .panels {{ display: grid; grid-template-columns: 1fr 1fr; gap: 22px; }}
    .panel-head {{ margin-bottom: 6px; }}
    .panel-title {{ font: 600 15px/1.25 var(--sans); color: var(--ink); }}
    .panel-sub {{ font: 400 12px/1.3 var(--mono); color: var(--muted); margin-top: 2px; }}
    .x-note {{ font: 400 12px/1 var(--mono); color: var(--danger); margin-left: auto; }}
    </style></head><body>
      <div>
        <div class="eyebrow">Real-Web Browser Benchmark · Memory Retention (Suites 2A & 2B)</div>
        <h1>Process-tree RAM over 30 live page navigations</h1>
        <div class="sub">Total RSS (MiB) of the browser and all child processes on 6 public pages cycled 5 times (Apple M3 Pro, Dec 28, 2026).</div>
      </div>
      <div class="card">
        <div class="legend">
          <span class="leg-item"><span class="swatch" style="background:#d9372b"></span>Blood Browser 0.1.12</span>
          <span class="leg-item"><span class="swatch dash"></span>Chrome Headless Shell</span>
          <span class="leg-item"><span class="swatch" style="background:#1f2bff"></span>Lightpanda 1.0.11</span>
          <span class="x-note">× = 15 s timeout / failed check</span>
        </div>
        <div class="panels">
          {render_panel(s2a, "Suite 2A: One persistent tab (RSS, MiB)", "30 sequential page.goto() in 1 open tab")}
          {render_panel(s2b, "Suite 2B: Fresh context per page (RSS, MiB)", "close() after every navigation (fresh CDP for Lightpanda)")}
        </div>
      </div>
      <div class="footer">
        <span>{cam_note}</span>
        <span><b>gainflow.ai/blog/headless-browser-benchmark-real-web</b></span>
      </div>
    </body></html>"""


def build_suite1_chart_html(summary: dict[str, Any]) -> str:
    s1 = summary["suite1"]
    order = [
        ("http_curl_cffi", "Plain HTTP (curl_cffi)", "No browser, Rust Markdown", True),
        ("lightpanda", "Lightpanda 1.0.11", "Zig + V8 over CDP", True),
        ("chrome_headless_shell", "Chrome Headless Shell", "Chromium reference baseline", False),
        ("blood_browser", "Blood Browser 0.1.12", "Blood + custom JS interpreter", False),
        ("camoufox", "Camoufox 0.5", "Firefox-based headless browser", False),
    ]
    max_ms = max(float(s1[k]["p95_ms_url_medians"] or 1000) for k, *_ in order if k in s1)
    axis_max = int(math.ceil(max_ms / 2000.0) * 2000)

    rows_html = []
    for key, name, tag, accent in order:
        d = s1.get(key)
        if not d:
            continue
        p50 = float(d["p50_ms_url_medians"] or 0)
        p95 = float(d["p95_ms_url_medians"] or 0)
        p50_pct = min(100.0, (p50 / axis_max) * 100.0)
        p95_pct = min(100.0, (p95 / axis_max) * 100.0)
        cats = d["by_category_urls"]
        cat_str = f"{cats['static_docs']['ok']}/10 · {cats['modern_web']['ok']}/12 · {cats['csr_spa']['ok']}/8"
        bar_cls = "accent" if key == "http_curl_cffi" else ("lp" if key == "lightpanda" else ("blood" if key == "blood_browser" else "ink"))
        p50_s = f"{p50:,.0f} ms" if p50 < 1000 else f"{p50 / 1000:.2f} s"
        p95_s = f"{p95:,.0f} ms" if p95 < 1000 else f"{p95 / 1000:.2f} s"
        rss_s = f"{round(float(d['peak_rss_mib'] or 0)):,} MiB"
        runs_s = f"{d['runs_passed']}/{d['total_runs']}"
        urls_s = f"{d['urls_passed_majority']}/30"
        rows_html.append(f"""
        <tr class="row-{bar_cls}">
          <td>
            <div class="ename">{name}</div>
            <div class="etag">{tag}</div>
          </td>
          <td class="num"><b>{urls_s}</b><small>{runs_s} runs</small></td>
          <td class="num mono-sm">{cat_str}</td>
          <td class="bar-cell">
            <div class="track">
              <div class="bar-p50" style="width:{p50_pct:.2f}%"></div>
              <div class="bar-p95" style="left:{p50_pct:.2f}%;width:{max(0.0, p95_pct - p50_pct):.2f}%"></div>
            </div>
          </td>
          <td class="num"><b>{p50_s}</b></td>
          <td class="num muted">{p95_s}</td>
          <td class="num"><b>{rss_s}</b></td>
        </tr>
        """)

    ticks = "".join(
        f'<span style="left:{(t / axis_max) * 100:.1f}%">{int(t / 1000)} s</span>'
        for t in range(0, axis_max + 1, 2000)
    )

    http_share = round(
        (s1.get("http_curl_cffi", {}).get("urls_passed_majority", 0) / max(summary["corpus"]["total_urls"], 1)) * 100
    )

    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    {font_face_css()}
    {BASE_CSS}
    table {{ width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }}
    thead th {{
      font: 500 11px/1.2 var(--mono); text-transform: uppercase; letter-spacing: 0.06em;
      color: var(--muted); text-align: left; padding: 0 10px 12px; border-bottom: 1px solid var(--line);
    }}
    thead th.num {{ text-align: right; }}
    tbody td {{ padding: 15px 10px; border-bottom: 1px solid var(--line); vertical-align: middle; }}
    tbody tr:last-child td {{ border-bottom: none; }}
    .ename {{ font: 600 15px/1.2 var(--sans); color: var(--ink); }}
    .etag {{ font: 400 12px/1.25 var(--sans); color: var(--muted); margin-top: 2px; }}
    .num {{ text-align: right; font: 400 14px/1.2 var(--mono); white-space: nowrap; }}
    .num b {{ font-weight: 600; color: var(--ink); }}
    .num small {{ display: block; font-size: 11px; color: var(--muted); margin-top: 2px; }}
    .num.muted {{ color: var(--muted); }}
    .mono-sm {{ font-size: 12px; color: var(--muted); }}
    .bar-cell {{ width: 290px; }}
    .axis {{ position: relative; height: 14px; }}
    .axis span {{ position: absolute; transform: translateX(-50%); font-size: 10px; white-space: nowrap; }}
    .axis span:first-child {{ transform: none; }}
    .axis span:last-child {{ transform: translateX(-100%); }}
    .track {{ position: relative; height: 12px; background: var(--sunken); border-radius: 6px; }}
    .bar-p50 {{ position: absolute; left: 0; top: 0; height: 12px; border-radius: 6px 0 0 6px; background: var(--ink); }}
    .bar-p95 {{ position: absolute; top: 0; height: 12px; border-radius: 0 6px 6px 0; box-shadow: inset 0 0 0 1.5px var(--ink); }}
    .row-accent .bar-p50, .row-lp .bar-p50 {{ background: var(--accent); }}
    .row-accent .bar-p95, .row-lp .bar-p95 {{ box-shadow: inset 0 0 0 1.5px var(--accent); }}
    .row-blood .bar-p50 {{ background: var(--danger); }}
    .row-blood .bar-p95 {{ box-shadow: inset 0 0 0 1.5px var(--danger); }}
    .legend-bar {{ display: flex; gap: 18px; margin-top: 12px; font: 400 12px/1 var(--mono); color: var(--muted); }}
    .box-solid {{ display: inline-block; width: 14px; height: 8px; background: var(--ink); border-radius: 2px; margin-right: 6px; vertical-align: middle; }}
    .box-out {{ display: inline-block; width: 14px; height: 8px; border: 1.5px solid var(--ink); border-radius: 2px; margin-right: 6px; vertical-align: middle; }}
    </style></head><body>
      <div>
        <div class="eyebrow">Real-Web Browser Benchmark · Suite 1 (3 Rounds × 30 Live Pages = 90 Runs / Engine)</div>
        <h1>Plain HTTP handles {http_share}% of live pages; Lightpanda wins lightweight JS</h1>
        <div class="sub">3-round per-URL median latency (p50 solid, p95 tail outlined), pass rates, and peak process-tree RAM.</div>
      </div>
      <div class="card">
        <table>
          <thead>
            <tr>
              <th>Engine</th>
              <th class="num">Passed</th>
              <th class="num">Static · SSR · CSR</th>
              <th><div class="axis">{ticks}</div></th>
              <th class="num">p50</th>
              <th class="num">p95</th>
              <th class="num">Peak RSS</th>
            </tr>
          </thead>
          <tbody>
            {"".join(rows_html)}
          </tbody>
        </table>
        <div class="legend-bar">
          <span><span class="box-solid"></span>Median (p50) of per-URL 3-round medians</span>
          <span><span class="box-out"></span>Slowest 5% (p95) tail</span>
          <span>Open-source extractor: selectolax + html-to-markdown (Rust)</span>
        </div>
      </div>
      <div class="footer">
        <span>Apple M3 Pro (12 cores, 36 GB RAM, macOS) · Fresh browser per round · 15 s page timeout</span>
        <span><b>gainflow.ai/blog/headless-browser-benchmark-real-web</b></span>
      </div>
    </body></html>"""


def build_suite3_chart_html(summary: dict[str, Any]) -> str:
    s3 = summary["suite3_concurrent"]
    order = [
        ("http_curl_cffi", "Plain HTTP (curl_cffi)", "4 async requests", "accent"),
        ("lightpanda_4conn", "Lightpanda 1.0.11", "4 CDP connections / 1 server*", "accent"),
        ("chrome_headless_shell", "Chrome Headless Shell", "4 contexts / 1 browser", "ink"),
        ("blood_browser", "Blood Browser 0.1.12", "4 contexts / 1 CDP", "danger"),
        ("camoufox", "Camoufox 0.5", "4 contexts / 1 browser", "ink"),
    ]
    max_pps = max(float(s3[k]["pages_per_sec"]) for k, *_ in order if k in s3)
    max_rss = max(float(s3[k]["peak_rss_mib"]) for k, *_ in order if k in s3)

    rows = []
    for key, name, note, tone in order:
        d = s3.get(key)
        if not d:
            continue
        pps = float(d["pages_per_sec"])
        rss = float(d["peak_rss_mib"])
        wall = float(d["wall_seconds"])
        ok = d["assertions_ok"]
        tot = d["pages"]
        rows.append(f"""
        <div class="s3-row tone-{tone}">
          <div class="s3-label">
            <div class="ename">{name}</div>
            <div class="etag">{note} · {ok}/{tot} passed</div>
          </div>
          <div class="s3-metric">
            <div class="m-bar"><span style="width:{(pps / max_pps) * 100:.1f}%"></span></div>
            <div class="m-val"><b>{pps:.2f}</b> p/s <small>({wall:.2f} s)</small></div>
          </div>
          <div class="s3-metric">
            <div class="m-bar rss"><span style="width:{(rss / max_rss) * 100:.1f}%"></span></div>
            <div class="m-val"><b>{round(rss):,}</b> MiB</div>
          </div>
        </div>
        """)

    lp_shared = s3.get("lightpanda", {})
    lp_note = ""
    if lp_shared:
        lp_note = (
            f"*Lightpanda shared-CDP 4x new_context() passed {lp_shared.get('assertions_ok', 0)}/12 "
            "(single context limit per CDP connection); 4 separate CDP connections passed 12/12."
        )

    lp_rss = float(s3.get("lightpanda_4conn", {}).get("peak_rss_mib") or 1)
    blood_rss = float(s3.get("blood_browser", {}).get("peak_rss_mib") or 1)
    ratio_s = f"{blood_rss / lp_rss:.1f}×" if lp_rss > 0 else ""

    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    {font_face_css()}
    {BASE_CSS}
    .s3-head {{
      display: grid; grid-template-columns: 318px 1fr 1fr; gap: 28px;
      padding-bottom: 12px; border-bottom: 1px solid var(--line);
      font: 500 11px/1.2 var(--mono); text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted);
    }}
    .s3-row {{
      display: grid; grid-template-columns: 318px 1fr 1fr; gap: 28px; align-items: center;
      padding: 18px 0; border-bottom: 1px solid var(--line);
    }}
    .s3-row:last-child {{ border-bottom: none; padding-bottom: 4px; }}
    .ename {{ font: 600 15px/1.2 var(--sans); color: var(--ink); }}
    .etag {{ font: 400 12px/1.3 var(--mono); color: var(--muted); margin-top: 3px; }}
    .s3-metric {{ display: flex; flex-direction: column; gap: 6px; }}
    .m-bar {{ height: 12px; background: var(--sunken); border-radius: 6px; overflow: hidden; }}
    .m-bar > span {{ display: block; height: 100%; border-radius: 6px; background: var(--ink); }}
    .tone-accent .m-bar > span {{ background: var(--accent); }}
    .tone-danger .m-bar > span {{ background: var(--danger); }}
    .m-val {{ font: 400 14px/1.2 var(--mono); color: var(--muted); font-variant-numeric: tabular-nums; }}
    .m-val b {{ color: var(--ink); font-weight: 600; }}
    .m-val small {{ font-size: 12px; color: var(--muted); }}
    </style></head><body>
      <div>
        <div class="eyebrow">Real-Web Browser Benchmark · Suite 3 (4× Concurrency on 12 Mixed Live Pages)</div>
        <h1>Under 4× load, Lightpanda uses {ratio_s} less RAM than Blood Browser</h1>
        <div class="sub">4 static docs + 4 modern SSR + 4 pure CSR SPAs fetched concurrently; true process-tree peak RSS sampled every 150 ms.</div>
      </div>
      <div class="card">
        <div class="s3-head">
          <div>Engine & setup</div>
          <div>Throughput (higher is better)</div>
          <div>Peak process-tree RAM (lower is better)</div>
        </div>
        {"".join(rows)}
      </div>
      <div class="footer">
        <span>{lp_note}</span>
        <span><b>gainflow.ai/blog/headless-browser-benchmark-real-web</b></span>
      </div>
    </body></html>"""


async def render_all() -> None:
    CHARTS.mkdir(parents=True, exist_ok=True)
    summary = json.loads((RES / "summary.json").read_text(encoding="utf-8"))
    pages = [
        ("ram-growth-30-steps.png", build_ram_chart_html(summary)),
        ("suite1-speed-and-pass.png", build_suite1_chart_html(summary)),
        ("suite3-concurrency.png", build_suite3_chart_html(summary)),
    ]
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True, executable_path=find_chrome_headless_shell()
        )
        ctx = await browser.new_context(
            viewport={"width": 1200, "height": 675},
            device_scale_factor=2,
        )
        page = await ctx.new_page()
        for fname, html in pages:
            await page.set_content(html, wait_until="load")
            out = CHARTS / fname
            await page.screenshot(path=str(out), type="png")
            print("Rendered", out)
        await ctx.close()
        await browser.close()


if __name__ == "__main__":
    asyncio.run(render_all())
