#!/usr/bin/env python3
"""Download national trail routes from NPS ArcGIS feature services into routes/CODE.geojson.

    python fetch_trails.py                      # fetch every trail listed in SOURCES below into routes/ next to this script
    python fetch_trails.py --url OREG=https://.../FeatureServer/0   # add or override one trail

Then:
    python add_trails.py

SOURCES is deliberately short. Only these services were seen in NPS listings, and the layer number
(/0) is an assumption. For any other trail, find its route layer on https://public-nps.opendata.arcgis.com
(open the dataset > "I want to use this" > "View API Resources", copy the layer URL ending in
/FeatureServer/<n>) and pass it with --url CODE=URL, or add it below.
A failed trail is reported and skipped; add_trails.py lists whatever is still missing.
Standard library only.
"""
import argparse, json, os, sys, urllib.parse, urllib.request

import metadata

ROOT = os.path.dirname(os.path.abspath(__file__))  # default folder; change with --root

A = "https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/"
SOURCES = {
    "SAFE": A + "SAFE_NHT/FeatureServer/0",   # layer name seen: SAFE_SantaFeNHT100k_ln
    "CALI": A + "CALI_NHT/FeatureServer/0",
    "ELCA": A + "ELCA_NHT/FeatureServer/0",
    "ELTE": A + "ELTE_NHT/FeatureServer/0",
    "TRTE": A + "TRTE_NHT/FeatureServer/0",
}


def fetch(layer_url, page=500):
    feats, offset = [], 0
    while True:
        q = urllib.parse.urlencode({"where": "1=1", "outFields": "*", "outSR": 4326, "f": "geojson",
                                    "resultOffset": offset, "resultRecordCount": page})
        with urllib.request.urlopen(layer_url.rstrip("/") + "/query?" + q, timeout=120) as r:
            body = json.load(r)
        if "error" in body:
            raise RuntimeError(body["error"].get("message", "service error"))
        rows = body.get("features") or []
        feats += rows
        offset += len(rows)
        if not rows or not (body.get("exceededTransferLimit") or body.get("properties", {}).get("exceededTransferLimit")):
            return feats


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=ROOT, help="folder that holds the page and routes/ (default %s)" % ROOT)
    ap.add_argument("--out", help="routes folder (default ROOT/routes)")
    ap.add_argument("--url", action="append", default=[], metavar="CODE=URL")
    a = ap.parse_args()
    src = dict(SOURCES)
    for u in a.url:
        c, _, url = u.partition("=")
        if not url:
            sys.exit("--url needs CODE=URL")
        src[c.upper()] = url
    a.out = a.out or os.path.join(a.root, "routes")
    os.makedirs(a.out, exist_ok=True)
    ok = 0
    for code, url in sorted(src.items()):
        try:
            feats = fetch(url)
            if not feats:
                raise RuntimeError("no features returned")
            # retrievedAt and sourceUrl are GeoJSON foreign members; add_trails.py records the oldest retrievedAt.
            json.dump({"type": "FeatureCollection", "features": feats, "retrievedAt": metadata.utc_now(), "sourceUrl": url}, open(os.path.join(a.out, code + ".geojson"), "w"))
            print("%s: %d features" % (code, len(feats)))
            ok += 1
        except Exception as e:
            print("%s: FAILED (%s) %s" % (code, e, url))
    print("%d of %d saved to %s/" % (ok, len(src), a.out))


if __name__ == "__main__":
    main()
