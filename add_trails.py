#!/usr/bin/env python3
"""Embed real trail routes into the Find a park page.

Usage:
    python add_trails.py
Reads  index.html  and the GeoJSON in  routes/  (both next to this script) and writes the routes
back into index.html. Routes already in the page are replaced, so it is safe to re-run.
Override with --root FOLDER, or pass the page, then files/folders, and -o OUT to write a copy.

The routes folder (or any list of files) holds GeoJSON downloaded from NPS, one file per trail.
The trail is identified by the file name: the first word of the name, in any case, must be the
unit code, e.g.  SAFE.geojson,  safe_nht.json,  OREG-route.geojson.
A FeatureCollection with a `c` property on each feature also works (the file name is then ignored).

Only LineString and MultiLineString geometry is used. Lines are simplified (Douglas-Peucker) and
rounded to 4 decimals (about 10 m) so the full set stays small enough to live inside the page.

Where to get the data: the NPS publishes each national trail's designated route as an ArcGIS
feature service on its Open Data site (search "National Trails System" on https://public-nps.opendata.arcgis.com).
Use the dataset's Download > GeoJSON option, or add /query?where=1%3D1&outFields=*&f=geojson to the
layer URL. Data in a projected CRS must be exported as WGS84 (EPSG:4326) longitude/latitude.

Standard library only.
"""
import argparse, glob, json, math, os, re, sys

import metadata
from inline_data import default_root, read_text, set_inline, write_text

ROOT = default_root()  # folder with the page and routes/; change with --root
PAGE = "index.html"


def dp(points, tol):
    """Iterative Douglas-Peucker on [lng, lat] points (tolerance in degrees)."""
    n = len(points)
    if n < 3:
        return points
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = points[a]
        bx, by = points[b]
        dx, dy = bx - ax, by - ay
        L = dx * dx + dy * dy
        best, idx = -1.0, -1
        for i in range(a + 1, b):
            px, py = points[i]
            if L == 0:
                d = (px - ax) ** 2 + (py - ay) ** 2
            else:
                t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L))
                d = (px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2
            if d > best:
                best, idx = d, i
        if best > tol * tol and idx != -1:
            keep[idx] = True
            stack.append((a, idx))
            stack.append((idx, b))
    return [p for p, k in zip(points, keep) if k]


def clean_line(coords, tol):
    pts = []
    for c in coords:
        if len(c) < 2 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in c[:2]):
            continue
        lng, lat = float(c[0]), float(c[1])
        if not (-180 <= lng <= 180 and -90 <= lat <= 90):
            raise ValueError("coordinates are outside lng/lat range; export the data as WGS84 (EPSG:4326)")
        pts.append([lng, lat])
    pts = dp(pts, tol)
    out = []
    for p in pts:
        q = [round(p[0], 4), round(p[1], 4)]
        if not out or out[-1] != q:
            out.append(q)
    return out if len(out) >= 2 else None


def lines_of(geom):
    if not geom:
        return
    t = geom.get("type")
    if t == "LineString":
        yield geom["coordinates"]
    elif t == "MultiLineString":
        for l in geom["coordinates"]:
            yield l
    elif t == "GeometryCollection":
        for g in geom.get("geometries", []):
            yield from lines_of(g)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", nargs="?", help="page to add routes to (default ROOT/%s)" % PAGE)
    ap.add_argument("inputs", nargs="*", help="GeoJSON files or folders (default ROOT/routes)")
    ap.add_argument("-o", "--out", help="output html path (default: update the page in place)")
    ap.add_argument("--root", default=ROOT, help="folder for default input/output (default %s)" % ROOT)
    ap.add_argument("--retrieved", help="when the routes were downloaded (UTC); default: the oldest retrievedAt that fetch_trails.py saved in the files, else unknown")
    ap.add_argument("--source-modified", help="when the NPS says it last changed the routes, if known (UTC)")
    ap.add_argument("--tolerance", type=float, default=0.0015, help="simplification in degrees (default 0.0015, about 150 m)")
    a = ap.parse_args()

    a.html = a.html or os.path.join(a.root, PAGE)
    a.inputs = a.inputs or [os.path.join(a.root, "routes")]
    a.out = a.out or a.html
    if not os.path.exists(a.html):
        sys.exit("Page not found: %s (put it there or pass its path / --root)" % a.html)
    html = read_text(a.html)
    m = re.search(r"var TRL=\{(.*?)\};", read_text(os.path.join(os.path.dirname(os.path.abspath(a.html)), "app.js")))
    if not m or "var INLINE={" not in html:
        sys.exit("This does not look like the Find a park page.")
    valid = set(re.findall(r'"(\w+)"\s*:\s*[\d.]+', m.group(1).lower()))

    files = []
    for i in a.inputs:
        files += sorted(glob.glob(os.path.join(i, "*.*json"))) if os.path.isdir(i) else [i]
    if not files:
        sys.exit("No GeoJSON files found.")

    routes = {}  # code -> list of lines
    stamps = []  # retrievedAt of each file that supplied routes (None if the file has none)
    for f in files:
        try:
            doc = json.load(open(f, encoding="utf-8"))
        except Exception as e:
            print("skip %s: %s" % (f, e)); continue
        feats = doc["features"] if doc.get("type") == "FeatureCollection" else [doc] if doc.get("type") == "Feature" else [{"type": "Feature", "properties": {}, "geometry": doc}]
        stem = re.match(r"[A-Za-z]+", os.path.basename(f))
        fcode = stem.group(0).lower() if stem else ""
        used = False
        for ft in feats:
            code = str((ft.get("properties") or {}).get("c") or fcode).lower()
            if code not in valid:
                print("skip %s: '%s' is not one of the trail codes in the page" % (os.path.basename(f), code)); break
            for l in lines_of(ft.get("geometry")):
                try:
                    cl = clean_line(l, a.tolerance)
                except ValueError as e:
                    sys.exit("%s: %s" % (f, e))
                if cl:
                    routes.setdefault(code.upper(), []).append(cl)
                    used = True
        if used:
            stamps.append(doc.get("retrievedAt") if isinstance(doc, dict) else None)

    if not routes:
        sys.exit("No usable routes were found.")
    fc = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"c": c}, "geometry": {"type": "MultiLineString", "coordinates": ls}}
        for c, ls in sorted(routes.items())]}
    blob = json.dumps(fc, separators=(",", ":"))
    html, replaced = set_inline(html, "trails.json", blob)
    retrieved = a.retrieved or (min(stamps) if stamps and all(stamps) else None)
    html = metadata.stamp_dataset(html, "trails", fc, retrieved_at=retrieved, source_modified=a.source_modified)
    write_text(a.out, html)

    print("%s %d trails, %d KB of route data -> %s" % ("Replaced routes with" if replaced else "Embedded", len(routes), len(blob) // 1024, a.out))
    missing = sorted(v.upper() for v in valid - {c.lower() for c in routes})
    if missing:
        print("Still shown as a single pin (no route supplied): " + ", ".join(missing))


if __name__ == "__main__":
    main()
