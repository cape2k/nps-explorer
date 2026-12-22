#!/usr/bin/env python3
"""Embed NPS unit boundary polygons in the Find a park page.

Source: the NPS Land Resources Division "nps_boundary" layer (FeatureServer layer 2) saved as GeoJSON with
UNIT_CODE and UNIT_NAME, for example with:
    .../FeatureServer/2/query?where=1%3D1&outFields=UNIT_CODE,UNIT_NAME&outSR=4326&maxAllowableOffset=0.0005&geometryPrecision=4&f=geojson

Usage:
    python add_boundaries.py                       # reads nps-boundary.json next to this script, updates index.html
    python add_boundaries.py boundaries.geojson    # another file
    python add_boundaries.py --dry-run             # report only, write nothing

A unit can be split over several features (park and preserve parts); they are merged into one MultiPolygon.
Units in the file replace the page's polygon for that unit. Units the file lacks keep what the page has.
Shapes are rounded to 4 decimals (about 10 m). A new shape with under half the old one's area (a collapsed or over-simplified shape) is rejected and the old one kept.
Whenever a shape's area is far from the unit's listed acreage, it is listed in the report (not blocked).

Standard library only.
"""
import argparse, collections, json, math, os, sys

import metadata
from geometry import MIN_RING_AREA, orient, signed_area
from inline_data import default_root, inline_spans, page_data, read_text, write_text

DECIMALS = 4


def clean_ring(ring):
    out = []
    for x, y in ring:
        pt = [round(x, DECIMALS), round(y, DECIMALS)]
        if not out or pt != out[-1]:
            out.append(pt)
    if len(out) >= 2 and out[0] != out[-1]:
        out.append(out[0])
    return out if len(out) >= 4 and abs(signed_area(out)) >= MIN_RING_AREA else None


def clean_polygon(poly):
    ext = clean_ring(poly[0])
    if ext is None:
        return None
    holes = [r for r in (clean_ring(h) for h in poly[1:]) if r]
    return orient([ext] + holes)


def polygons(geom):
    if not geom:
        return []
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    if geom["type"] == "MultiPolygon":
        return geom["coordinates"]
    return []


def ring_km2(r):
    k = math.cos(math.radians(sum(p[1] for p in r) / len(r)))
    a = 0.0
    for (x1, y1), (x2, y2) in zip(r, r[1:]):
        a += x1 * k * y2 - x2 * k * y1
    return abs(a) / 2 * 111.32 * 110.57


def area_km2(polys):
    return sum(ring_km2(p[0]) - sum(ring_km2(h) for h in p[1:]) for p in polys)


def npoints(polys):
    return sum(len(r) for p in polys for r in p)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("source", nargs="?", help="boundary GeoJSON (default ROOT/nps-boundary.json)")
    ap.add_argument("--root", default=default_root(), help="folder with index.html (default: this script's folder)")
    ap.add_argument("--html", help="page to update (default ROOT/index.html)")
    ap.add_argument("-o", "--out", help="write here instead of updating the page")
    ap.add_argument("--dry-run", action="store_true", help="report only, write nothing")
    ap.add_argument("--retrieved", help="when the source file was downloaded (UTC YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ); recorded as unknown if omitted")
    ap.add_argument("--source-modified", help="when the NPS says it last changed the layer, if known (UTC)")
    a = ap.parse_args()
    a.source = a.source or os.path.join(a.root, "nps-boundary.json")
    a.html = a.html or os.path.join(a.root, "index.html")

    src = json.load(open(a.source, encoding="utf-8"))
    if src.get("exceededTransferLimit"):
        sys.exit("The file is incomplete (the service hit its record limit). Download it again.")
    groups = collections.OrderedDict()
    for f in src["features"]:
        code = (f.get("properties") or {}).get("UNIT_CODE")
        if code:
            groups.setdefault(code, []).extend(p for p in map(clean_polygon, polygons(f.get("geometry"))) if p)

    html = read_text(a.html)
    spans = inline_spans(html)
    s, e = spans["ne.json"]
    ne = json.loads(html[s:e])
    parks = {p[0]: p for p in page_data(html, os.path.dirname(os.path.abspath(a.html)))["parks.json"]["parks"]}
    old = {f["properties"]["c"]: f for f in ne["parks"]}

    replaced, added, kept_old, skipped = [], [], [], []
    for code, polys in groups.items():
        if code not in parks:
            skipped.append(code)
            continue
        if not polys or area_km2(polys) <= 0:
            if code in old:
                kept_old.append(code)
            continue
        if code in old and area_km2(polys) < 0.5 * area_km2(old[code]["geometry"]["coordinates"]):
            kept_old.append(code)  # the new shape lost most of the old area, e.g. over-simplified
            continue
        feat = {"type": "Feature",
                "properties": {"c": code, "n": old[code]["properties"]["n"] if code in old else parks[code][1]},
                "geometry": {"type": "MultiPolygon", "coordinates": polys}}
        if code in old:
            old[code] = feat
            replaced.append(code)
        else:
            old[code] = feat
            added.append(code)
    order = [f["properties"]["c"] for f in ne["parks"]] + added
    ne["parks"] = [old[c] for c in order]

    odd = []
    for c in order:
        acres = parks[c][4]
        if acres and c in groups:
            ratio = area_km2(old[c]["geometry"]["coordinates"]) / (acres * 0.00404686)
            if ratio < 0.5 or ratio > 2:
                odd.append((round(ratio, 2), c, parks[c][1], acres))
    odd.sort()

    print("Replaced %d, added %d, kept old for %d %s, not in the page's units: %d %s" %
          (len(replaced), len(added), len(kept_old), kept_old, len(skipped), skipped))
    print("Units without a polygon now: %d" % sum(1 for c in parks if c not in old))
    print("Boundary points: %d" % sum(npoints(f["geometry"]["coordinates"]) for f in ne["parks"]))
    if odd:
        print("Shape area vs listed acreage differs by more than 2x (ratio = shape/listed):")
        for r in odd:
            print("  ", r)
    if a.dry_run:
        return
    blob = json.dumps(ne, separators=(",", ":"), ensure_ascii=False)
    out = html[:s] + blob + html[e:]
    out = metadata.stamp_dataset(out, "boundaries", ne, retrieved_at=a.retrieved, source_modified=a.source_modified)
    write_text(a.out or a.html, out)
    print("ne.json %d KB -> %d KB; wrote %s" % ((e - s) // 1024, len(blob) // 1024, a.out or a.html))


if __name__ == "__main__":
    main()
