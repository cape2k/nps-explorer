"""Geographic data rules. See docs/geography.md."""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from geometry import orient, signed_area  # noqa: E402
from inline_data import page_data  # noqa: E402

HTML = (ROOT / "index.html").read_text(encoding="utf-8")
DATA = page_data(HTML, ROOT)
PARKS = DATA["parks.json"]["parks"]
NE, GEO = DATA["ne.json"], DATA["geo.json"]
AREAS, LINES = {"Polygon", "MultiPolygon"}, {"LineString", "MultiLineString"}


def layer(value):
    """Layers are stored as a FeatureCollection, a list of Features, or one bare geometry."""
    if isinstance(value, list):
        return value
    return value["features"] if value["type"] == "FeatureCollection" else [{"type": "Feature", "geometry": value}]


LAYERS = [
    (NE["parks"], AREAS), (NE["lakes"], AREAS), (NE["roads"], LINES), (NE["rivers"], LINES),
    (layer(GEO["states"]), AREAS), (layer(GEO["nation"]), AREAS), (layer(GEO["neigh"]), AREAS),
    (layer(GEO["counties"]), LINES), (layer(GEO["stateBorders"]), LINES),
    (DATA.get("trails.json", {}).get("features", []), LINES),
]


def valid_point(point):
    return (len(point) == 2 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in point)
            and -180 <= point[0] <= 180 and -90 <= point[1] <= 90)


def parts(geometry, single):
    c = geometry["coordinates"]
    return [c] if geometry["type"] == single else c if geometry["type"] == "Multi" + single else []


def test_unit_points_are_lng_lat():
    points = [(p[2], p[3]) for p in PARKS]
    points += [(v[1], v[2]) for rows in DATA["parks.json"]["vc"].values() for v in rows]
    assert all(valid_point(p) for p in points)
    # Every unit lies in this latitude band, so swapped pairs show up
    assert all(-20 <= lat <= 75 for _, lat in points)


def test_features_and_geometry_types():
    for features, allowed in LAYERS:
        for f in features:
            assert f["type"] == "Feature"
            assert f["geometry"] and f["geometry"]["type"] in allowed and f["geometry"]["coordinates"]


def test_coordinates_rings_and_lines():
    for features, _ in LAYERS:
        for f in features:
            g = f["geometry"]
            for line in parts(g, "LineString"):
                assert len(line) >= 2 and all(valid_point(p) for p in line)
            for polygon in parts(g, "Polygon"):
                for i, ring in enumerate(polygon):
                    assert len(ring) >= 4 and ring[0] == ring[-1] and all(valid_point(p) for p in ring)
                    area = signed_area(ring)
                    assert area >= -1e-12 if i == 0 else area <= 1e-12, "ring winding: run geometry.py"


def test_unit_features_are_identified_by_code():
    codes = {p[0] for p in PARKS}
    for features in (NE["parks"], DATA.get("trails.json", {}).get("features", [])):
        assert all(f["properties"]["c"] in codes for f in features)


def test_orient():
    clockwise = [[0, 0], [0, 1], [1, 1], [1, 0], [0, 0]]
    outer, hole = orient([clockwise, clockwise])
    assert signed_area(outer) > 0 > signed_area(hole)
