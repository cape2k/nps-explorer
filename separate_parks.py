#!/usr/bin/env python3
"""Move the park dataset out of index.html into data/parks.json (a one-time change; safe to re-run).

    python3 separate_parks.py [--root FOLDER]

Writes data/parks.json (the page's "parks.json" entry: parks, vc, sb, info), removes that entry and the old
fetchLocal() stub from index.html, and checks that the file parses back to exactly what the page held. The app now
fetches data/parks.json, so open the page through a web server. See docs/data-architecture.md.
Standard library only.
"""
import argparse, json, os, re, sys

from inline_data import default_root, dumps_external, external_path, inline_spans, read_text, write_text

KEY = "parks.json"
STUB = re.compile(r"function fetchLocal\(u\)\{return Promise\.resolve\(\{ok:true,json:function\(\)\{return INLINE\[u\]\}\}\)\}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=default_root(), help="folder with index.html (default: this script's folder)")
    a = ap.parse_args()
    page = os.path.join(a.root, "index.html")
    html = read_text(page)
    spans = inline_spans(html)
    if KEY not in spans:
        print("Nothing to do: %s is not embedded in index.html." % KEY)
        return 0
    start, end = spans[KEY]
    data = json.loads(html[start:end])
    for k, kind in (("parks", list), ("vc", dict), ("sb", dict)):
        if not isinstance(data.get(k), kind) or not data[k]:
            sys.exit("FAIL: the embedded %s has no usable %r; nothing was changed." % (KEY, k))
    target = external_path(a.root, KEY)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    write_text(target, dumps_external(data))
    with open(target, encoding="utf-8", newline="") as f:
        if json.load(f) != data:
            sys.exit("FAIL: %s does not read back the same; index.html was not changed." % target)
    first = html.rindex(json.dumps(KEY), 0, start)  # the key sits just before its value
    last = end
    while html[last] in " \t\r\n":
        last += 1
    if html[last] == ",":
        last += 1
    else:  # last entry: take the comma before it instead
        while html[first - 1] in " \t\r\n":
            first -= 1
        if html[first - 1] == ",":
            first -= 1
    html = html[:first] + html[last:]
    html = STUB.sub("", html, count=1)
    if KEY in inline_spans(html):
        sys.exit("FAIL: could not remove the entry; index.html was not changed.")
    write_text(page, html)
    print("OK: %d units moved to %s; index.html is %.1f MB." % (len(data["parks"]), target, len(html) / 1e6))
    return 0


if __name__ == "__main__":
    sys.exit(main())
