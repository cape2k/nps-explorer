#!/usr/bin/env python3
"""Remove boundary rings with no area from the data embedded in index.html. Then run:
    python metadata.py stamp boundaries
"""
import argparse, json, os

from geometry import MIN_RING_AREA, signed_area
from inline_data import default_root, inline_spans, read_text, write_text


def flat(ring):
    return abs(signed_area(ring)) < MIN_RING_AREA


def remove_flat(parks):
    """Edit the boundary features in place. Returns [(unit code, rings removed)]."""
    report = []
    for feature in parks:
        g = feature["geometry"]
        multi = g["type"] == "MultiPolygon"
        polys = g["coordinates"] if multi else [g["coordinates"]]
        kept = [[p[0]] + [h for h in p[1:] if not flat(h)] for p in polys if not flat(p[0])]
        removed = sum(map(len, polys)) - sum(map(len, kept))
        if not removed:
            continue
        if not kept:
            raise SystemExit("%s would have no shape left; nothing was saved." % feature["properties"]["c"])
        g["coordinates"] = kept if multi else kept[0]
        report.append((feature["properties"]["c"], removed))
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=default_root(), help="folder with index.html")
    path = os.path.join(ap.parse_args().root, "index.html")
    html = read_text(path)
    start, end = inline_spans(html)["ne.json"]
    ne = json.loads(html[start:end])
    report = remove_flat(ne["parks"])
    if not report:
        print("No zero-area rings found.")
        return
    write_text(path, html[:start] + json.dumps(ne, separators=(",", ":"), ensure_ascii=False) + html[end:])
    for code, count in report:
        print("%s: removed %d ring(s)" % (code, count))


if __name__ == "__main__":
    main()
