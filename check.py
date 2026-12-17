#!/usr/bin/env python3
"""Sanity-check index.html: the embedded data parses, every park record fits schema/park.schema.json, unit codes
agree across datasets, and the page JS has no syntax errors. The park rules live in validate_parks.py, the
geographic rules in validate_geo.py.

    python3 check.py [--root FOLDER]

Exits 1 and lists every problem if anything is wrong. JS syntax is checked only if `node` is installed.
Standard library only.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile

import validate_geo
import validate_parks
from inline_data import default_root, inline_spans, read_text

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
    data = {k: json.loads(html[s:e]) for k, (s, e) in spans.items()}
    for k in REQUIRED:
        if k not in data:
            bad("missing data entry %s" % k)
    if errs:
        sys.exit("FAIL:\n  " + "\n  ".join(errs))

    parks = data["parks.json"]
    plist = parks.get("parks") or []
    # unit codes of well-formed rows; validate_parks reports the malformed ones below
    cset = {p[0] for p in plist if isinstance(p, list) and p and isinstance(p[0], str)}
    try:
        for issue in validate_parks.validate(data):
            bad("park records: %s" % (issue,))
    except (OSError, ValueError) as e:
        bad("cannot validate the park records against schema/park.schema.json: %s" % e)
    for ft in data["ne.json"].get("parks") or []:
        c = (ft.get("properties") or {}).get("c")
        if c not in cset:
            bad("boundary polygon for unknown unit %s" % c)

    try:
        for issue in validate_geo.validate_page(data):
            if issue.severity == validate_geo.ERROR:
                bad("geography: %s" % (issue,))
    except (OSError, ValueError) as e:
        bad("cannot validate the geographic data: %s" % e)

    m = re.search(r"var TRL=\{(.*?)\};", read_text(os.path.join(a.root, "app.js")))
    trl = {c.upper() for c in re.findall(r'"(\w+)"\s*:\s*[\d.]+', m.group(1))} if m else set()
    if not trl:
        bad("could not read the TRL trail table")
    for c in sorted(trl - cset):
        bad("trail code %s is in TRL but not in parks.json" % c)

    tr = data.get("trails.json")
    if tr:
        for ft in tr.get("features") or []:
            c = (ft.get("properties") or {}).get("c")
            if c not in cset:
                bad("trail route for unknown unit %s" % c)
            elif c not in trl:
                bad("trail route for %s, which is not in TRL" % c)
            if (ft.get("geometry") or {}).get("type") not in ("LineString", "MultiLineString"):
                bad("trail route for %s is not a line" % c)

    v = data.get("visit.json")
    if v:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v.get("asof", ""))):
            bad("visit.json asof %r is not YYYY-MM-DD" % v.get("asof"))
        for c in v.get("parks") or {}:
            if c not in cset:
                bad("visitor info for unknown unit %s" % c)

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
    print("OK: %d units, %d trail codes, %d routes, visit snapshot %s" % (
        len(plist), len(trl), len((tr or {}).get("features") or []), (v or {}).get("asof", "none")))


if __name__ == "__main__":
    main()
