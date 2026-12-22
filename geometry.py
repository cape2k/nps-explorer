#!/usr/bin/env python3
"""Wind polygon rings in index.html the RFC 7946 way: outer rings counterclockwise, holes clockwise.

Only the order of points changes. Safe to re-run. See docs/geography.md.
"""
import json
import os

from inline_data import default_root, inline_spans, read_text, set_inline, write_text


# Square degrees. Below this a ring is a point or a line (allowing for float noise); the smallest real ring is about 5e-9.
MIN_RING_AREA = 1e-10


def signed_area(ring):
    """Positive when counterclockwise. Zero for a degenerate ring, which has no direction."""
    x0, y0 = ring[0]
    return sum((a[0] - x0) * (b[1] - y0) - (b[0] - x0) * (a[1] - y0) for a, b in zip(ring, ring[1:])) / 2


def orient(polygon):
    out = []
    for i, ring in enumerate(polygon):
        area = signed_area(ring)
        wrong = area < 0 if i == 0 else area > 0
        out.append(ring[::-1] if wrong else ring)
    return out


def orient_geometry(geometry):
    if geometry["type"] == "Polygon":
        geometry["coordinates"] = orient(geometry["coordinates"])
    elif geometry["type"] == "MultiPolygon":
        geometry["coordinates"] = [orient(p) for p in geometry["coordinates"]]


def main():
    path = os.path.join(default_root(), "index.html")
    html = read_text(path)
    for key in ("geo.json", "ne.json"):
        start, end = inline_spans(html)[key]
        data = json.loads(html[start:end])
        for layer in data.values():
            if isinstance(layer, dict):
                layer = layer.get("features", [])
            for item in layer:
                if isinstance(item, dict) and "geometry" in item:
                    orient_geometry(item["geometry"])
        html, _ = set_inline(html, key, json.dumps(data, separators=(",", ":"), ensure_ascii=False))
    write_text(path, html)
    print("Polygon rings in %s follow RFC 7946" % path)


if __name__ == "__main__":
    main()
