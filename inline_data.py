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


# Entries that live in their own file instead of in the page. The app reads them with fetch(); every script and
# test reads them through page_data() below, so a file here and an INLINE entry look the same to them.
EXTERNAL = {"parks.json": "data/parks.json"}


def external_path(root, key):
    return os.path.join(root, *EXTERNAL[key].split("/"))


def read_external(root, key):
    with open(external_path(root, key), encoding="utf-8") as f:
        return json.load(f)


def page_data(html, root=None):
    """Every data entry the app uses, parsed: the INLINE entries of `html`, plus each EXTERNAL file under `root`
    that the page does not also embed (an embedded entry wins). A missing external file is simply left out, so
    the validators report it as a missing entry. A file that is there but cannot be parsed raises ValueError."""
    data = {k: json.loads(html[a:b]) for k, (a, b) in inline_spans(html).items()}
    for key in EXTERNAL:
        if key not in data and root is not None and os.path.isfile(external_path(root, key)):
            try:
                data[key] = read_external(root, key)
            except ValueError as e:
                raise ValueError("%s is not valid JSON: %s" % (EXTERNAL[key], e)) from e
    return data


def dumps_external(data):
    """The file text: the same JSON as the page held, with one record per line so git diffs stay readable."""
    def d(v):
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    parts = []
    for k, v in data.items():
        if isinstance(v, list):
            body = "[\n" + ",\n".join(d(x) for x in v) + "\n]"
        elif isinstance(v, dict):
            body = "{\n" + ",\n".join("%s:%s" % (d(a), d(b)) for a, b in v.items()) + "\n}"
        else:
            body = d(v)
        parts.append("%s:%s" % (d(k), body))
    return "{\n" + ",\n".join(parts) + "\n}\n"
