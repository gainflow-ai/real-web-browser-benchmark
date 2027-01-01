"""Render the README images from summary.json in results/ (or $BENCH_OUT_DIR).

Every number and every claim in a title comes from summary.json; a claim that a
new run no longer supports stops the script instead of being drawn.
"""

from __future__ import annotations

import asyncio
import base64
import html
import json
import os
import pathlib
import sys
from typing import Any

from playwright.async_api import async_playwright

from host import OUT_DIR as RES

ROOT = pathlib.Path(__file__).resolve().parent
CHARTS = ROOT / "charts"
ASSETS = ROOT / "assets"
FONT_DIR = pathlib.Path(os.environ.get("CHART_FONT_DIR", ""))

W, H = 1200, 675
BANNER_H = 480
SOCIAL = (1280, 640)

NAMES = {
    "http_curl_cffi": "Plain HTTP",
    "lightpanda": "Lightpanda",
    "chrome_headless_shell": "Chrome",
    "blood_browser": "Blood Browser",
    "moli": "Moli",
    "camoufox": "Camoufox",
    "obscura": "Obscura",
    "kitesurf": "Kitesurf",
}
ENGINES = list(NAMES)
BROWSERS = ENGINES[1:]
KINDS = [
    ("static_docs", "Static docs"),
    ("modern_web", "Server-rendered"),
    ("csr_spa", "Client-rendered"),
]
# The lightest ways to read a page carry the accent, everything else is ink.
STRONG = {"http_curl_cffi", "lightpanda"}

THEMES = {
    "light": {
        "bg": "#f5f2eb",
        "ink": "#1a1916",
        "muted": "rgba(26,25,22,.68)",
        "line": "rgba(26,25,22,.14)",
        "strong": "#1f2bff",
        "bar": "#1a1916",
        "danger": "#d9372b",
        "logo": "gainflow-lockup.svg",
    },
    "dark": {
        "bg": "#1a1916",
        "ink": "#f5f2eb",
        "muted": "rgba(245,242,235,.72)",
        "line": "rgba(245,242,235,.18)",
        "strong": "#ffffff",
        "bar": "rgba(245,242,235,.42)",
        "danger": "#ff7a6e",
        "logo": "gainflow-lockup-on-dark.svg",
    },
}


def claim(ok: bool, text: str) -> str:
    """A title, only when the results still support it."""
    if not ok:
        raise SystemExit(f"summary.json no longer supports: {text}")
    return text


def mem(d: dict[str, Any], stat: str = "peak") -> float:
    """PSS in MiB where the run recorded it (Linux), RSS otherwise."""
    return float(d.get(f"{stat}_pss_mib") or d.get(f"{stat}_rss_mib") or 0)


def step_mem(sample: dict[str, Any]) -> float:
    return float(sample.get("pss_mib") or sample["rss_mib"])


def whole(value: float) -> int:
    """Round half up, the same way as the README tables."""
    return int(value + 0.5)


def fmt_ms(ms: float) -> str:
    return f"{whole(ms)} ms" if ms < 1000 else f"{ms / 1000:.2f} s"


def same_ms(s: dict[str, Any], e: str) -> float:
    return float(s["suite1"][e]["http_pages_net_p50_ms"])


def four(s: dict[str, Any], e: str) -> dict[str, Any]:
    """Suite 3 as each engine supports it: Lightpanda allows one context per connection."""
    return s["suite3_concurrent"]["lightpanda_4conn" if e == "lightpanda" else e]


def font_css() -> str:
    faces = [
        ("Sentient", 400, "sentient-400.woff2"),
        ("Switzer", 400, "switzer-400.woff2"),
        ("Switzer", 500, "switzer-500.woff2"),
        ("Switzer", 600, "switzer-600.woff2"),
    ]
    rules = []
    for family, weight, name in faces:
        path = FONT_DIR / name
        if os.environ.get("CHART_FONT_DIR") and path.exists():
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            rules.append(
                f"@font-face{{font-family:'{family}';font-weight:{weight};"
                f"src:url('data:font/woff2;base64,{data}') format('woff2')}}"
            )
    return "".join(rules)


def logo(theme: str, height: int) -> str:
    svg = (ASSETS / THEMES[theme]["logo"]).read_bytes()
    data = base64.b64encode(svg).decode("ascii")
    return f'<img class="logo" alt="" style="height:{height}px" src="data:image/svg+xml;base64,{data}">'


CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font-family:'Switzer',-apple-system,'Inter',sans-serif;
  -webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
.page{width:var(--w);height:var(--h);padding:44px 52px 36px;display:flex;flex-direction:column}
.logo{display:block}
h1{font:400 46px/1.1 'Sentient',Georgia,serif;letter-spacing:-.018em;text-wrap:balance}
.sub{margin-top:12px;font-size:22px;line-height:1.35;color:var(--muted)}
.foot{margin-top:auto;padding-top:18px;display:flex;align-items:center;justify-content:space-between;
  font-size:18px;color:var(--muted)}
.foot span{max-width:900px}
.rows{margin-top:22px}
.row,.cols{display:grid;grid-template-columns:172px 1fr 116px 128px;gap:24px;align-items:center}
.row{height:47px;border-top:1px solid var(--line)}
.cols{padding-bottom:8px;font-size:18px;color:var(--muted)}
.cols b,.row b,.row i{text-align:right}
.cols b{font-weight:400}
.row span{font-size:22px;font-weight:500}
.row b{font-size:23px;font-weight:600}
.row i{font-style:normal;font-size:21px;color:var(--muted)}
.bar{height:18px;border-radius:0 4px 4px 0;background:var(--bar)}
.strong .bar{background:var(--strong)}
svg text{font-family:'Switzer',-apple-system,'Inter',sans-serif}
.cover{display:grid;grid-template-columns:1fr 500px;gap:64px;align-items:center;flex:1}
.cover h1{font-size:62px;line-height:1.05;margin-top:0}
.cover .sub{margin-top:20px}
.kind{display:flex;justify-content:space-between;font-size:20px;color:var(--muted);margin-bottom:8px}
.kind b{font-weight:500;color:var(--ink)}
.tiles{display:grid;grid-template-columns:repeat(12,1fr);gap:8px;margin-bottom:18px}
.tiles i{aspect-ratio:4/5;border-radius:5px;box-shadow:inset 0 0 0 2px var(--muted)}
.tiles i.ok{background:var(--strong);box-shadow:none}
.key{display:flex;gap:28px;font-size:18px;padding-top:14px;border-top:1px solid var(--line)}
.key span{display:inline-flex;align-items:center;gap:9px}
.key i{width:12px;height:15px;border-radius:3px;box-shadow:inset 0 0 0 2px var(--muted)}
.key i.ok{background:var(--strong);box-shadow:none}
.top{margin-bottom:26px}
"""


def page(theme: str, body: str, size: tuple[int, int] = (W, H)) -> str:
    t = THEMES[theme]
    tokens = ";".join(f"--{k}:{v}" for k, v in t.items() if k != "logo")
    return (
        f"<!doctype html><meta charset=utf-8><style>{font_css()}"
        f":root{{{tokens};--w:{size[0]}px;--h:{size[1]}px}}{CSS}</style>"
        f'<div class="page">{body}</div>'
    )


def framed(theme: str, title: str, sub: str, body: str, note: str) -> str:
    return page(
        theme,
        f"<h1>{html.escape(title)}</h1><p class=sub>{html.escape(sub)}</p>{body}"
        f'<div class="foot"><span>{html.escape(note)}</span>{logo(theme, 30)}</div>',
    )


def bars(rows: list[tuple[str, float, str, str]], heads: tuple[str, str]) -> str:
    top = max(v for _, v, _, _ in rows)
    out = [f'<div class="cols"><span></span><span></span><b>{heads[0]}</b><b>{heads[1]}</b></div>']
    for e, v, label, extra in rows:
        out.append(
            f'<div class="row{" strong" if e in STRONG else ""}"><span>{NAMES[e]}</span>'
            f'<div><div class="bar" style="width:{v / top * 100:.2f}%"></div></div>'
            f"<b>{label}</b><i>{extra}</i></div>"
        )
    return f'<div class="rows">{"".join(out)}</div>'


def speed(s: dict[str, Any], theme: str) -> str:
    n = s["suite1"]["http_curl_cffi"]["urls_passed_majority"]
    order = sorted(ENGINES, key=lambda e: same_ms(s, e))
    faster = [e for e in BROWSERS if same_ms(s, e) < same_ms(s, "chrome_headless_shell")]
    missed = set(s["suite1"]["http_curl_cffi"]["deterministic_failures"])
    short = [
        f"{NAMES[e]} returned {n - len(own)} of the {n}."
        for e in ENGINES
        if (own := set(s["suite1"][e]["deterministic_failures"]) - missed)
    ]
    return framed(
        theme,
        claim(faster == ["lightpanda", "blood_browser"], "Of 7 browsers, only Lightpanda and Blood Browser beat Chrome on time"),
        f"Median time to the full page, on the {n} live pages that plain HTTP could read too",
        bars(
            [
                (
                    e,
                    same_ms(s, e),
                    fmt_ms(same_ms(s, e)),
                    f"{s['suite1'][e]['urls_passed_majority']} of {s['corpus']['total_urls']}",
                )
                for e in order
            ],
            ("Time", "Pages passed"),
        ),
        " ".join([*short, "Kitesurf ran in Cloudflare's Docker image, not on Workers."]),
    )


def four_pages(s: dict[str, Any], theme: str) -> str:
    moli, chrome = four(s, "moli"), four(s, "chrome_headless_shell")
    ok = abs(moli["wall_seconds"] / chrome["wall_seconds"] - 1) < 0.05
    ok = ok and 0.35 < mem(moli) / mem(chrome) < 0.5
    order = sorted(ENGINES, key=lambda e: mem(four(s, e)))
    return framed(
        theme,
        claim(ok, "With four pages open, Moli kept Chrome's pace on under half the memory"),
        "Highest memory of the browser and all its processes, 12 pages read four at a time",
        bars(
            [
                (
                    e,
                    mem(four(s, e)),
                    f"{whole(mem(four(s, e))):,} MiB",
                    f"{four(s, e)['wall_seconds']:.1f} s",
                )
                for e in order
            ],
            ("Memory", "All 12 pages"),
        ),
        "Passed 12 of 12, except plain HTTP (8) and Kitesurf in Docker (11).",
    )


def memory(s: dict[str, Any], theme: str) -> str:
    suite, t = s["suite2a_persistent_tab"], THEMES[theme]
    shown = [e for e in BROWSERS if e != "camoufox"]
    end = {e: step_mem(suite[e]["rss_series"][-1]) for e in BROWSERS}
    w, h, left, right, top, bottom = 1096, 420, 46, 208, 12, 38
    y_max, steps = 700, suite["chrome_headless_shell"]["steps_attempted"]
    claim(max(mem(suite[e]) for e in shown) < y_max, "every line but Camoufox fits under 700 MiB")

    def x(step: float) -> float:
        return left + step / steps * (w - left - right)

    def y(mib: float) -> float:
        return h - bottom - mib / y_max * (h - top - bottom)

    out = []
    for tick in range(0, y_max, 200):
        out.append(
            f'<line x1="{left}" x2="{w - right}" y1="{y(tick):.1f}" y2="{y(tick):.1f}" stroke="{t["line"]}"/>'
            f'<text x="{left - 10}" y="{y(tick) + 6:.1f}" text-anchor="end" font-size="18" fill="{t["muted"]}">{tick}</text>'
        )
    for tick in (0, 10, 20, 30):
        out.append(
            f'<text x="{x(tick):.1f}" y="{h - 8}" text-anchor="middle" font-size="18" fill="{t["muted"]}">{tick}</text>'
        )
    loud = {"lightpanda": t["strong"], "kitesurf": t["ink"]}
    for e in sorted(shown, key=lambda e: e in loud):
        points = [(0, mem(suite[e], "baseline"))]
        points += [(p["step"], step_mem(p)) for p in suite[e]["rss_series"]]
        path = " ".join(f"{x(a):.1f},{y(b):.1f}" for a, b in points)
        out.append(
            f'<polyline points="{path}" fill="none" stroke="{loud.get(e, t["muted"])}" '
            f'stroke-width="{4 if e in loud else 1.75}" stroke-linejoin="round" stroke-linecap="round"/>'
        )
    floor = 0.0
    for e in sorted(shown, key=lambda e: -end[e]):
        at = max(y(end[e]), floor)
        floor = at + 27
        weight = 600 if e in loud else 500
        out.append(
            f'<text x="{w - right + 16}" y="{at + 7:.1f}" font-size="22" font-weight="{weight}" '
            f'fill="{loud.get(e, t["muted"])}">{NAMES[e]} {whole(end[e]):,}</text>'
        )
    ratio = end["kitesurf"] / end["lightpanda"]
    return framed(
        theme,
        claim(ratio > 5, f"After {steps} page loads in one tab: Kitesurf {whole(end['kitesurf'])} MiB, Lightpanda {whole(end['lightpanda'])}"),
        "Memory in MiB after each page load, with shared memory counted once",
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="margin-top:20px">{"".join(out)}</svg>',
        f"Kitesurf ran in Cloudflare's Docker image, not on Workers. Camoufox ended at {whole(end['camoufox']):,}, off this scale.",
    )


def cover(s: dict[str, Any], theme: str, size: tuple[int, int]) -> str:
    http, total = s["suite1"]["http_curl_cffi"], s["corpus"]["total_urls"]
    kinds = []
    for key, label in KINDS:
        k = http["by_category_urls"][key]
        tiles = "".join(f'<i class="{"ok" if i < k["ok"] else ""}"></i>' for i in range(k["total"]))
        kinds.append(
            f'<div class="kind"><span>{label}</span><b>{k["ok"]} of {k["total"]}</b></div>'
            f'<div class="tiles">{tiles}</div>'
        )
    return page(
        theme,
        f'<div class="top">{logo(theme, 38)}</div><div class="cover"><div>'
        f"<h1>{http['urls_passed_majority']} of {total} live pages did not need a headless browser</h1>"
        f'<p class="sub">Plain HTTP and {len(BROWSERS)} headless browsers on the same {total} public pages, '
        f"{s['host']['rounds']} times each.</p></div><div>{''.join(kinds)}"
        '<div class="key"><span><i class="ok"></i>Plain HTTP was enough</span>'
        "<span><i></i>Needed a browser</span></div></div></div>",
        size,
    )


def find_chrome_headless_shell() -> str | None:
    base = pathlib.Path.home() / (
        "Library/Caches/ms-playwright" if sys.platform == "darwin" else ".cache/ms-playwright"
    )
    shells = sorted(
        base.glob("chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell")
    )
    return str(shells[-1]) if shells else None


async def main() -> None:
    s = json.loads((RES / "summary.json").read_text())
    CHARTS.mkdir(exist_ok=True)
    jobs: list[tuple[str, str, tuple[int, int]]] = [
        ("social-preview.png", cover(s, "light", SOCIAL), SOCIAL),
        ("share-1200x675.png", cover(s, "light", (W, H)), (W, H)),
    ]
    for theme in THEMES:
        tail = "" if theme == "light" else "-dark"
        jobs += [
            (f"banner{tail}.png", cover(s, theme, (W, BANNER_H)), (W, BANNER_H)),
            (f"suite1-speed-and-pass{tail}.png", speed(s, theme), (W, H)),
            (f"ram-growth-30-steps{tail}.png", memory(s, theme), (W, H)),
            (f"suite3-concurrency{tail}.png", four_pages(s, theme), (W, H)),
        ]
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=find_chrome_headless_shell())
        tab = await browser.new_page(device_scale_factor=2)
        for name, markup, (w, h) in jobs:
            await tab.set_viewport_size({"width": w, "height": h})
            await tab.set_content(markup)
            await tab.evaluate("document.fonts.ready")
            over = await tab.evaluate(
                "[document.documentElement.scrollWidth-innerWidth,document.documentElement.scrollHeight-innerHeight]"
            )
            if max(over) > 0:
                raise SystemExit(f"{name}: content is larger than the image by {over}")
            await tab.screenshot(path=CHARTS / name)
            print(name)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
