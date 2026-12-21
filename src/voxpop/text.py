from __future__ import annotations

import html
import re

from bs4 import BeautifulSoup

_ws = re.compile(r"[ \t]+")
_nl = re.compile(r"\n{3,}")


def html_to_text(s: str | None) -> str:
    """Turn the small HTML fragments platforms put in comments into plain text."""
    if not s:
        return ""
    soup = BeautifulSoup(s, "html.parser")
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for p in soup.find_all("p"):
        p.insert_after("\n\n")
    for a in soup.find_all("a"):
        href = a.get("href")
        label = a.get_text()
        if href and label and label.strip() not in href:
            a.replace_with(f"{label} ({href})")
    text = html.unescape(soup.get_text())
    text = _ws.sub(" ", text)
    return _nl.sub("\n\n", text).strip()
