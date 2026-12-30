"""Render 3 PNG charts from summary.json in results/ (or $BENCH_OUT_DIR)."""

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

from host import OUT_DIR as RES

ROOT = pathlib.Path(__file__).resolve().parent
CHARTS = ROOT / "charts"
FONT_DIR = pathlib.Path(os.environ.get("CHART_FONT_DIR", ""))


def mem(d: dict[str, Any], stat: str = "peak") -> float:
    """PSS in MiB where the run recorded it (Linux), RSS otherwise."""
    return float(d.get(f"{stat}_pss_mib") or d.get(f"{stat}_rss_mib") or 0)


def step_mem(sample: dict[str, Any]) -> float:
    return float(sample.get("pss_mib") or sample["rss_mib"])


def mem_name(summary: dict[str, Any]) -> str:
    chrome = summary["suite1"]["chrome_headless_shell"]
    return "PSS" if chrome.get("peak_pss_mib") else "RSS"


def host_name(summary: dict[str, Any]) -> str:
    host = summary["host"]
    if not host.get("cpu"):
        return host["platform"]
    cpu = host["cpu"].replace("(R)", "")
    system = "Linux" if host["platform"].startswith("Linux") else "macOS"
    return f"{cpu}, {host['cpu_count']} cores, {round(host['ram_gib'])} GB RAM, {system}"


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
  --moli: #0f8a5f;
  --obscura: #7c3aed;
  --kitesurf: #e05d19;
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
  padding: 28px 42px 24px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.eyebrow {
  font: 500 11.5px/1.2 var(--mono);
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--muted);
  margin-bottom: 6px;
}
h1 {
  font: 400 30px/1.12 var(--serif);
  letter-spacing: -0.015em;
  color: var(--ink);
  margin-bottom: 5px;
}
.sub {
  font: 400 14.5px/1.35 var(--sans);
  color: var(--muted);
}
.card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 16px 24px;
}
.footer {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 24px;
  font: 400 11.5px/1.35 var(--mono);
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
        ("kitesurf", "Kitesurf 2026.12.7", "#e05d19", "", 2.6),
        ("chrome_headless_shell", "Chrome Headless Shell", "#1a1916", "6 4", 2.0),
        ("moli", "Moli 1.1.38", "#0f8a5f", "", 2.4),
        ("obscura", "Obscura 0.3.0", "#7c3aed", "", 2.2),
        ("blood_browser", "Blood Browser 0.1.12", "#d9372b", "", 2.2),
        ("lightpanda", "Lightpanda 1.0.11", "#1f2bff", "", 2.6),
    ]

    max_y_val = 400.0
    for suite in (s2a, s2b):
        for ek, _, _, _, _ in engines:
            d = suite.get(ek)
            if d:
                max_y_val = max(max_y_val, mem(d))
    y_max = int(math.ceil(max_y_val / 200.0) * 200)
    y_ticks = [int(y_max * i / 4) for i in range(5)]

    def render_panel(suite: dict[str, Any], title: str, subtitle: str) -> str:
        w, h = 516, 336
        pad_l, pad_r, pad_t, pad_b = 42, 130, 14, 42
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
                f'fill="rgba(26,25,22,0.55)" font-family="ui-monospace,Menlo,monospace" font-size="10.5">{yt}</text>'
            )
        for xt in (0, 5, 10, 15, 20, 25, 30):
            xx = sx(xt)
            grid_lines.append(
                f'<text x="{xx:.1f}" y="{h - 21}" text-anchor="middle" '
                f'fill="rgba(26,25,22,0.55)" font-family="ui-monospace,Menlo,monospace" font-size="10.5">{xt}</text>'
            )

        paths = []
        markers = []
        end_labels: list[tuple[float, float, str, str]] = []
        for ek, label, color, dash, sw in engines:
            d = suite.get(ek)
            if not d:
                continue
            pts = [(0, mem(d, "baseline"))]
            for s in d.get("rss_series", []):
                pts.append((int(s["step"]), step_mem(s)))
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
                    cx, cy = sx(int(s["step"])), sy(step_mem(s))
                    markers.append(
                        f'<g transform="translate({cx:.1f},{cy:.1f})">'
                        f'<line x1="-3.5" y1="-3.5" x2="3.5" y2="3.5" stroke="{color}" stroke-width="1.8" />'
                        f'<line x1="3.5" y1="-3.5" x2="-3.5" y2="3.5" stroke="{color}" stroke-width="1.8" />'
                        f"</g>"
                    )
            _, last_val = pts[-1]
            completed = d.get("steps_completed", 0)
            attempted = d.get("steps_attempted", 30)
            short = {
                "kitesurf": "KS",
                "chrome_headless_shell": "Ch",
                "moli": "Mo",
                "obscura": "Ob",
                "blood_browser": "Bl",
                "lightpanda": "LP",
            }[ek]
            end_labels.append(
                (sy(last_val), sy(last_val), color, f"{short} {round(last_val)}M ({completed}/{attempted})")
            )

        # Space out right-margin callouts cleanly with zero overlap and inside bounds
        end_labels.sort(key=lambda x: x[0])
        min_gap = 16.0
        placed: list[list[Any]] = []
        for raw_y, adj_y, color, txt in end_labels:
            if placed and adj_y - placed[-1][1] < min_gap:
                adj_y = placed[-1][1] + min_gap
            placed.append([raw_y, adj_y, color, txt])
        max_y_label = pad_t + ph - 2
        if placed and placed[-1][1] > max_y_label:
            shift = placed[-1][1] - max_y_label
            for p in placed:
                p[1] -= shift
            for i in range(len(placed) - 2, -1, -1):
                if placed[i + 1][1] - placed[i][1] < min_gap:
                    placed[i][1] = placed[i + 1][1] - min_gap

        label_svg = []
        x_end = w - pad_r
        for raw_y, adj_y, color, txt in placed:
            label_svg.append(
                f'<line x1="{x_end + 2:.1f}" y1="{raw_y:.1f}" x2="{x_end + 8:.1f}" y2="{adj_y:.1f}" '
                f'stroke="{color}" stroke-width="1.2" opacity="0.65" />'
                f'<text x="{x_end + 10:.1f}" y="{adj_y + 3.5:.1f}" text-anchor="start" '
                f'fill="{color}" font-family="ui-monospace,Menlo,monospace" font-size="10.2" font-weight="600">{txt}</text>'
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
            <text x="{pad_l + pw / 2:.1f}" y="{h - 4}" text-anchor="middle" fill="rgba(26,25,22,0.50)" font-family="ui-monospace,Menlo,monospace" font-size="10">Navigation step (6 live pages × 5 cycles)</text>
          </svg>
        </div>
        """

    cam_note = ""
    if cam_a or cam_b:
        a_str = f"{round(mem(cam_a, 'baseline'))} to {round(step_mem(cam_a['rss_series'][-1]))} MiB ({cam_a.get('steps_completed', 0)}/30)" if cam_a else "n/a"
        b_str = f"{round(mem(cam_b, 'baseline'))} to {round(step_mem(cam_b['rss_series'][-1]))} MiB ({cam_b.get('steps_completed', 0)}/30)" if cam_b else "n/a"
        cam_note = f"Camoufox 0.5.11 (off scale): persistent tab {a_str}; fresh context {b_str}."

    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    {font_face_css()}
    {BASE_CSS}
    .legend {{
      display: flex; flex-wrap: wrap; gap: 16px; align-items: center; margin-bottom: 12px;
      font: 500 12px/1 var(--sans);
    }}
    .leg-item {{ display: inline-flex; align-items: center; gap: 6px; }}
    .swatch {{ width: 14px; height: 3px; border-radius: 2px; display: inline-block; }}
    .swatch.dash {{ background: repeating-linear-gradient(90deg, #1a1916 0 5px, transparent 5px 8px); height: 2px; }}
    .panels {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
    .panel-head {{ margin-bottom: 4px; }}
    .panel-title {{ font: 600 14.5px/1.25 var(--sans); color: var(--ink); }}
    .panel-sub {{ font: 400 11.5px/1.3 var(--mono); color: var(--muted); margin-top: 2px; }}
    .x-note {{ font: 400 11.5px/1 var(--mono); color: var(--danger); margin-left: auto; }}
    </style></head><body>
      <div>
        <div class="eyebrow">Real-Web Browser Benchmark · Memory Retention (Suites 2A &amp; 2B)</div>
        <h1>Process-tree RAM over 30 live page navigations (7 browsers)</h1>
        <div class="sub">{mem_name(summary)} (MiB) of the browser and all its processes, 6 public pages cycled 5 times ({host_name(summary)}).</div>
      </div>
      <div class="card">
        <div class="legend">
          <span class="leg-item"><span class="swatch" style="background:#e05d19"></span>Kitesurf (KS)</span>
          <span class="leg-item"><span class="swatch dash"></span>Chrome (Ch)</span>
          <span class="leg-item"><span class="swatch" style="background:#0f8a5f"></span>Moli (Mo)</span>
          <span class="leg-item"><span class="swatch" style="background:#7c3aed"></span>Obscura (Ob)</span>
          <span class="leg-item"><span class="swatch" style="background:#d9372b"></span>Blood (Bl)</span>
          <span class="leg-item"><span class="swatch" style="background:#1f2bff"></span>Lightpanda (LP)</span>
          <span class="x-note">× = timeout / failed check</span>
        </div>
        <div class="panels">
          {render_panel(s2a, f"Suite 2A: One persistent tab ({mem_name(summary)}, MiB)", "30 sequential page.goto() in 1 open tab")}
          {render_panel(s2b, f"Suite 2B: Fresh context per page ({mem_name(summary)}, MiB)", "close() after every page (fresh CDP for LP & KS)")}
        </div>
      </div>
      <div class="footer">
        <span>{cam_note}</span>
        <span><b>github.com/gainflow-ai/real-web-browser-benchmark</b></span>
      </div>
    </body></html>"""


def build_suite1_chart_html(summary: dict[str, Any]) -> str:
    s1 = summary["suite1"]
    order = [
        ("http_curl_cffi", "Plain HTTP (curl_cffi)", "No browser, Rust Markdown", "accent"),
        ("lightpanda", "Lightpanda 1.0.11", "Zig + V8 over CDP", "accent"),
        ("chrome_headless_shell", "Chrome Headless Shell", "Chromium reference baseline", "ink"),
        ("blood_browser", "Blood Browser 0.1.12", "Blood + custom JS engine", "danger"),
        ("moli", "Moli 1.1.38", "Rust + V8, on-demand layout", "moli"),
        ("camoufox", "Camoufox 0.5.11", "Firefox-based headless browser", "ink"),
        ("obscura", "Obscura 0.3.0", "Rust + V8 + native render", "obscura"),
        ("kitesurf", "Cloudflare Kitesurf 2026.12.7", "Docker workerd + Rust/WASM", "kitesurf"),
    ]
    order = [row for row in order if row[0] in s1]
    order.sort(key=lambda row: float(s1.get(row[0], {}).get("http_pages_net_p50_ms") or math.inf))
    max_ms = max(float(s1[k]["http_pages_net_p50_ms"] or 1000) for k, *_ in order)
    axis_max = int(math.ceil(max_ms / 200.0) * 200)
    step = 300 if axis_max == 1200 else (200 if axis_max <= 1000 else 400)

    rows_html = []
    for key, name, tag, tone in order:
        d = s1[key]
        p50 = float(d["p50_ms_url_medians"] or 0)
        same = float(d["http_pages_net_p50_ms"] or 0)
        same_pct = min(100.0, (same / axis_max) * 100.0)
        cats = d["by_category_urls"]
        cat_str = f"{cats['static_docs']['ok']}/10 · {cats['modern_web']['ok']}/12 · {cats['csr_spa']['ok']}/8"
        p50_s = f"{p50:,.0f} ms" if p50 < 1000 else f"{p50 / 1000:.2f} s"
        same_s = f"{same:,.0f} ms" if same < 1000 else f"{same / 1000:.2f} s"
        rss_s = f"{round(mem(d)):,} MiB"
        runs_s = f"{d['runs_passed']}/{d['total_runs']}"
        urls_s = f"{d['urls_passed_majority']}/30"
        rows_html.append(f"""
        <tr class="row-{tone}">
          <td>
            <div class="ename">{name}</div>
            <div class="etag">{tag}</div>
          </td>
          <td class="num"><b>{urls_s}</b><small>{runs_s} runs</small></td>
          <td class="num mono-sm">{cat_str}</td>
          <td class="bar-cell">
            <div class="track">
              <div class="bar" style="width:{same_pct:.2f}%"></div>
            </div>
          </td>
          <td class="num"><b>{same_s}</b></td>
          <td class="num muted">{p50_s}</td>
          <td class="num"><b>{rss_s}</b></td>
        </tr>
        """)

    ticks = "".join(
        f'<span style="left:{(t / axis_max) * 100:.1f}%">{t}</span>'
        for t in range(0, axis_max + 1, step)
    )

    http_ok = s1["http_curl_cffi"]["urls_passed_majority"]
    total_urls = summary["corpus"]["total_urls"]

    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    {font_face_css()}
    {BASE_CSS}
    table {{ width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }}
    thead th {{
      font: 500 10.5px/1.2 var(--mono); text-transform: uppercase; letter-spacing: 0.06em;
      color: var(--muted); text-align: left; padding: 0 8px 9px; border-bottom: 1px solid var(--line);
    }}
    thead th.num {{ text-align: right; }}
    tbody td {{ padding: 8px 8px; border-bottom: 1px solid var(--line); vertical-align: middle; }}
    tbody tr:last-child td {{ border-bottom: none; }}
    .ename, .etag {{ white-space: nowrap; }}
    .ename {{ font: 600 13.5px/1.15 var(--sans); color: var(--ink); }}
    .etag {{ font: 400 11px/1.2 var(--sans); color: var(--muted); margin-top: 2px; }}
    .num {{ text-align: right; font: 400 13px/1.15 var(--mono); white-space: nowrap; }}
    .num b {{ font-weight: 600; color: var(--ink); }}
    .num small {{ display: block; font-size: 10px; color: var(--muted); margin-top: 1px; }}
    .num.muted {{ color: var(--muted); }}
    .mono-sm {{ font-size: 11.5px; color: var(--muted); }}
    .bar-cell {{ width: 255px; }}
    .axis {{ position: relative; height: 13px; }}
    .axis span {{ position: absolute; transform: translateX(-50%); font-size: 9.5px; white-space: nowrap; }}
    .axis span:first-child {{ transform: none; }}
    .axis span:last-child {{ transform: translateX(-100%); }}
    .track {{ position: relative; height: 10px; background: var(--sunken); border-radius: 5px; }}
    .bar {{ height: 10px; border-radius: 5px; background: var(--ink); }}
    .row-accent .bar {{ background: var(--accent); }}
    .row-moli .bar {{ background: var(--moli); }}
    .row-obscura .bar {{ background: var(--obscura); }}
    .row-kitesurf .bar {{ background: var(--kitesurf); }}
    .row-danger .bar {{ background: var(--danger); }}
    .note {{ margin-top: 8px; font: 400 11.5px/1.35 var(--sans); color: var(--muted); }}
    </style></head><body>
      <div>
        <div class="eyebrow">Real-Web Browser Benchmark · Suite 1 (8 Engines × 30 Live Pages × 3 Rounds = 720 Runs)</div>
        <h1>{http_ok} of {total_urls} live pages did not need a headless browser</h1>
        <div class="sub">Bars: median time (ms) on the same {http_ok} pages for every engine, without the scripted wait after load.</div>
      </div>
      <div class="card">
        <table>
          <thead>
            <tr>
              <th>Engine</th>
              <th class="num">Passed</th>
              <th class="num">Static · SSR · CSR</th>
              <th><div class="axis">{ticks}</div></th>
              <th class="num">Same {http_ok}</th>
              <th class="num">With wait</th>
              <th class="num">Peak {mem_name(summary)}</th>
            </tr>
          </thead>
          <tbody>
            {"".join(rows_html)}
          </tbody>
        </table>
        <div class="note">"With wait" is the median over all passing pages including scripted waits up to 2 s (plain HTTP has no wait). Kitesurf ran in its default Docker image.</div>
      </div>
      <div class="footer">
        <span>{host_name(summary)} · Fresh browser per round · 15 s page timeout</span>
        <span><b>github.com/gainflow-ai/real-web-browser-benchmark</b></span>
      </div>
    </body></html>"""


def build_suite3_chart_html(summary: dict[str, Any]) -> str:
    s3 = summary["suite3_concurrent"]
    kitesurf_key = "kitesurf"
    if "kitesurf" in s3 and "kitesurf_4conn" in s3:
        if (s3["kitesurf_4conn"]["assertions_ok"], -mem(s3["kitesurf_4conn"])) > (
            s3["kitesurf"]["assertions_ok"],
            -mem(s3["kitesurf"]),
        ):
            kitesurf_key = "kitesurf_4conn"

    order = [
        ("http_curl_cffi", "Plain HTTP (curl_cffi)", "4 async requests", "accent"),
        ("lightpanda_4conn", "Lightpanda 1.0.11", "4 CDP connections / 1 server*", "accent"),
        ("blood_browser", "Blood Browser 0.1.12", "4 contexts / 1 CDP", "danger"),
        ("moli", "Moli 1.1.38", "4 contexts / 1 browser", "moli"),
        ("chrome_headless_shell", "Chrome Headless Shell", "4 contexts / 1 browser", "ink"),
        ("camoufox", "Camoufox 0.5.11", "4 contexts / 1 browser", "ink"),
        ("obscura", "Obscura 0.3.0", "4 contexts / 1 browser", "obscura"),
        (kitesurf_key, "Cloudflare Kitesurf 2026.12.7", s3.get(kitesurf_key, {}).get("concurrency_setup", "Docker"), "kitesurf"),
    ]
    order = [row for row in order if row[0] in s3]
    order.sort(key=lambda row: (-s3[row[0]]["assertions_ok"] if row[0] != "http_curl_cffi" else -999, -float(s3[row[0]]["pages_per_sec"])))

    max_pps = max(float(s3[k]["pages_per_sec"]) for k, *_ in order)
    max_rss = max(mem(s3[k]) for k, *_ in order)

    rows = []
    for key, name, note, tone in order:
        d = s3[key]
        pps = float(d["pages_per_sec"])
        rss = mem(d)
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
            f"*Lightpanda shared-CDP 4x new_context() passed {lp_shared.get('assertions_ok', 0)}/12; "
            "4 separate CDP connections passed 12/12."
        )

    lp_mem = mem(s3["lightpanda_4conn"])
    chrome_mem = mem(s3["chrome_headless_shell"])
    ratio_s = f"{chrome_mem / lp_mem:.1f}x"

    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    {font_face_css()}
    {BASE_CSS}
    .s3-head {{
      display: grid; grid-template-columns: 330px 1fr 1fr; gap: 26px;
      padding-bottom: 9px; border-bottom: 1px solid var(--line);
      font: 500 10.5px/1.2 var(--mono); text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted);
    }}
    .s3-row {{
      display: grid; grid-template-columns: 330px 1fr 1fr; gap: 26px; align-items: center;
      padding: 9px 0; border-bottom: 1px solid var(--line);
    }}
    .s3-row:last-child {{ border-bottom: none; padding-bottom: 2px; }}
    .ename {{ font: 600 13.5px/1.15 var(--sans); color: var(--ink); }}
    .etag {{ font: 400 11px/1.25 var(--mono); color: var(--muted); margin-top: 2px; }}
    .s3-metric {{ display: flex; flex-direction: column; gap: 4px; }}
    .m-bar {{ height: 10px; background: var(--sunken); border-radius: 5px; overflow: hidden; }}
    .m-bar > span {{ display: block; height: 100%; border-radius: 5px; background: var(--ink); }}
    .tone-accent .m-bar > span {{ background: var(--accent); }}
    .tone-moli .m-bar > span {{ background: var(--moli); }}
    .tone-obscura .m-bar > span {{ background: var(--obscura); }}
    .tone-kitesurf .m-bar > span {{ background: var(--kitesurf); }}
    .tone-danger .m-bar > span {{ background: var(--danger); }}
    .m-val {{ font: 400 12.5px/1.15 var(--mono); color: var(--muted); font-variant-numeric: tabular-nums; }}
    .m-val b {{ color: var(--ink); font-weight: 600; }}
    .m-val small {{ font-size: 11px; color: var(--muted); }}
    </style></head><body>
      <div>
        <div class="eyebrow">Real-Web Browser Benchmark · Suite 3 (4× Concurrency on 12 Mixed Live Pages)</div>
        <h1>At 4 pages, Lightpanda used {ratio_s} less RAM than Chrome</h1>
        <div class="sub">4 static docs + 4 modern SSR + 4 pure CSR SPAs concurrently; peak {mem_name(summary)} of all browser processes, sampled every 150 ms.</div>
      </div>
      <div class="card">
        <div class="s3-head">
          <div>Engine &amp; setup</div>
          <div>Throughput (higher is better)</div>
          <div>Peak {mem_name(summary)} (lower is better)</div>
        </div>
        {"".join(rows)}
      </div>
      <div class="footer">
        <span>{lp_note}</span>
        <span><b>github.com/gainflow-ai/real-web-browser-benchmark</b></span>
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
