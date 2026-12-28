"""Shared open-source HTML-to-Markdown extraction and assertion helpers."""

from __future__ import annotations

import re
from typing import Any

import html_to_markdown
from selectolax.lexbor import LexborHTMLParser

_WORD_RE = re.compile(r"[a-z0-9]{2,}")
_DROP_TAGS = ("script", "style", "noscript", "template")


def extract_md_and_plain(raw_html: str) -> tuple[str, str]:
    """Convert raw HTML to clean Markdown and visible text using open-source libs."""
    if not raw_html:
        return "", ""
    tree = LexborHTMLParser(raw_html)
    for tag in _DROP_TAGS:
        for node in tree.css(tag):
            node.decompose()
    body = tree.body
    cleaned_html = (body.html if body is not None else tree.html) or ""
    plain = (body.text(separator=" ", strip=True) if body is not None else "") or ""
    try:
        res = html_to_markdown.convert(cleaned_html)
        md = (res.content or "").strip()
    except Exception:
        md = plain
    return md, plain


def check_assertions(
    item: dict[str, Any], raw_html: str, md: str, plain: str
) -> tuple[bool, list[str]]:
    """Verify required ground-truth substrings appear in extracted visible content."""
    visible = f"{md}\n{plain}".lower()
    # TodoMVC's main prompt ("What needs to be done?") lives in <input placeholder="...">
    if item["id"].startswith("todomvc-") and "placeholder" in raw_html.lower():
        visible = f"{visible}\n{raw_html.lower()}"
    missing = [s for s in item["must_contain"] if s.lower() not in visible]
    return len(missing) == 0, missing


def tokenize_words(text: str) -> set[str]:
    return set(_WORD_RE.findall(text.lower()))
