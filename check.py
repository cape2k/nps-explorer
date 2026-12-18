#!/usr/bin/env python3
"""Sanity-check index.html: the embedded data parses, every park record fits schema/park.schema.json, datasets
agree about units, and the page JS has no syntax errors. The park rules live in validate_parks.py, the
geographic rules in validate_geo.py and the cross-dataset rules in validate_links.py.

    python3 check.py [--root FOLDER]

Exits 1 and lists every problem if anything is wrong. JS syntax is checked only if `node` is installed.
Standard library only.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile

import metadata
import validate_geo
import validate_links
import validate_parks
from inline_data import default_root, inline_spans, page_data, read_text

REQUIRED = ["parks.json", "geo.json", "ne.json"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=default_root())
    a = ap.parse_args()
    path = os.path.join(a.root, "index.html")
    errs = []

    def bad(m):
        errs.append(m)

    html = read_text(path)
    try:
        spans = inline_spans(html)
    except Exception as e:
        sys.exit("FAIL: cannot parse the INLINE data block: %s" % e)
    try:
        data = page_data(html, a.root)
    except (OSError, ValueError) as e:
        sys.exit("FAIL: cannot read the page data: %s" % e)
    for k in REQUIRED:
        if k not in data:
            bad("missing data entry %s" % k)
    if errs:
        sys.exit("FAIL:\n  " + "\n  ".join(errs))

    parks = data["parks.json"]
    plist = parks.get("parks") or []
    try:
        for issue in validate_parks.validate(data):
            bad("park records: %s" % (issue,))
    except (OSError, ValueError) as e:
        bad("cannot validate the park records against schema/park.schema.json: %s" % e)
    try:
        for issue in validate_geo.validate_page(data):
            if issue.severity == validate_geo.ERROR:
                bad("geography: %s" % (issue,))
    except (OSError, ValueError) as e:
        bad("cannot validate the geographic data: %s" % e)

    app = read_text(os.path.join(a.root, "app.js"))
    unmatched = 0
    try:
        for issue in validate_links.duplicate_keys(html) + validate_links.validate(data, app):
            if issue.severity == validate_links.ERROR:
                bad("cross-dataset: %s" % (str(issue),))
            else:
                unmatched += 1
    except (OSError, ValueError) as e:
        bad("cannot validate the links between datasets: %s" % e)
    m = re.search(r"var TRL=\{(.*?)\};", app)
    trl = re.findall(r'"(\w+)"\s*:\s*[\d.]+', m.group(1)) if m else []
    tr = data.get("trails.json")

    v = data.get("visit.json")
    if v:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v.get("asof", ""))):
            bad("visit.json asof %r is not YYYY-MM-DD" % v.get("asof"))

    meta = data.get(metadata.META_KEY)
    if meta is None:
        print("note: no dataset metadata in the page; run python3 metadata.py init")
    else:
        rest = {k: x for k, x in data.items() if k != metadata.META_KEY}
        for issue in metadata.problems(meta, rest):
            bad("dataset metadata: %s" % issue)
        for did in metadata.stale(meta, rest):
            print("note: %s changed since its metadata was stamped; run python3 metadata.py stamp %s" % (did, did))

    css = read_text(os.path.join(a.root, "styles.css")).replace("\r\n", "\n")
    blocks = [
        re.search(r"^:root\{(.*?)\n\}", css, re.S | re.M),
        re.search(r'@media \(prefers-color-scheme:dark\)\{\s*:root:not\(\[data-theme="light"\]\)\{(.*?)\}\s*\}', css, re.S),
        re.search(r':root\[data-theme="dark"\]\{(.*?)\}', css, re.S),
    ]
    if not all(blocks):
        bad("could not read the light and dark color blocks in styles.css")
    else:
        def tokens(m):
            out = {}
            for d in m.group(1).split(";"):
                if ":" in d:
                    k, v = d.split(":", 1)
                    out[k.strip()] = v.strip()
            return out
        light, auto, forced = (tokens(m) for m in blocks)
        for k in sorted(set(auto) | set(forced)):
            if auto.get(k) != forced.get(k):
                bad("dark colors differ for %s: automatic %r, forced %r (styles.css)" % (k, auto.get(k), forced.get(k)))
            if k not in light and k != "color-scheme":
                bad("dark color %s has no light value (styles.css)" % k)

    if shutil.which("node"):
        i = html.index("<script>var INLINE=")
        j = html.index("</script>", i)
        with tempfile.TemporaryDirectory() as d:
            for n, src in (("data.js", html[i + 8:j]), ("app.js", read_text(os.path.join(a.root, "app.js")))):
                f = os.path.join(d, n)
                open(f, "w", encoding="utf-8").write(src)
                r = subprocess.run(["node", "--check", f], capture_output=True, text=True)
                if r.returncode:
                    bad("JS syntax error in %s: %s" % (n, r.stderr.strip().splitlines()[0] if r.stderr.strip() else "unknown"))
    else:
        print("note: node not found, skipping JS syntax check")

    if errs:
        more = ["... and %d more" % (len(errs) - 50)] if len(errs) > 50 else []
        sys.exit("FAIL: %d problem(s)\n  " % len(errs) + "\n  ".join(errs[:50] + more))
    if unmatched:
        print("note: %d unmatched or doubtful cross-dataset records; run validate_links.py to see them" % unmatched)
    print("OK: %d units, %d trail codes, %d routes, visit snapshot %s" % (
        len(plist), len(trl), len((tr or {}).get("features") or []), (v or {}).get("asof", "none")))


if __name__ == "__main__":
    main()
