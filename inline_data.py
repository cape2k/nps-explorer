"""Helpers for the page's `var INLINE={...}` data block.

Shared by add_trails.py and add_visitor_info.py. The block holds the page's data files
("parks.json", "trails.json", "visit.json", ...) as one JSON object. These helpers find and
replace single entries by position, so the rest of the 10 MB page is left byte-for-byte alone.

Standard library only.
"""
import json
import os

MARK = "var INLINE={"
_dec = json.JSONDecoder()


def default_root():
    """Folder that holds this script, and with it the page and routes/."""
    return os.path.dirname(os.path.abspath(__file__))


def read_text(path):
    # newline="" keeps the file's own line endings, so only the data changes.
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write_text(path, text):
    # Write to a temporary file first, so a crash never leaves a half-written page.
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)


def inline_spans(html):
    """Return {key: (start, end)}: where each top-level entry's value sits in the page text."""
    i = html.index(MARK) + len(MARK)
    spans = {}
    while True:
        while html[i] in " \t\r\n,":
            i += 1
        if html[i] == "}":
            return spans
        key, i = _dec.raw_decode(html, i)
        while html[i] in " \t\r\n:":
            i += 1
        _, j = _dec.raw_decode(html, i)
        spans[key] = (i, j)
        i = j


def set_inline(html, key, blob):
    """Put `blob` (a JSON string) in as INLINE[key]. Returns (new_html, replaced_existing)."""
    spans = inline_spans(html)
    if key in spans:
        a, b = spans[key]
        return html[:a] + blob + html[b:], True
    i = html.index(MARK) + len(MARK)
    sep = "" if html[i] == "}" else ","
    return html[:i] + json.dumps(key) + ":" + blob + sep + html[i:], False
