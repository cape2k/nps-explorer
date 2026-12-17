"""Static regression tests for the MapLibre setup.

They read app.js and index.html as text, so they need no browser, no network and no MapLibre:

    pytest tests/test_map_init.py

The browser tests in test_app.py cover the running map; these catch a renamed source, a dropped option or
a missing data key quickly, with a clear message.
"""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from inline_data import inline_spans, read_text  # noqa: E402

APP = read_text(str(ROOT / "app.js"))
HTML = read_text(str(ROOT / "index.html"))


def function_body(name):
    start = APP.index("function %s(" % name)
    end = APP.find("\nfunction ", start + 10)
    return APP[start:end if end != -1 else len(APP)]


def map_options():
    """The text inside new maplibregl.Map( ... )."""
    start = APP.index("new maplibregl.Map(")
    open_idx = APP.index("(", start)
    depth, in_str = 0, False
    for i in range(open_idx, len(APP)):
        c = APP[i]
        if c == '"':
            in_str = not in_str
        elif not in_str:
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return APP[open_idx + 1:i]
    raise AssertionError("unbalanced parentheses after new maplibregl.Map(")


def style_sources():
    return set(re.findall(r'(?<![\w"])(\w+):\{type:"geojson"', function_body("buildStyle")))


def style_layers():
    return re.findall(r'\{id:"(\w+)",type:"(\w+)"', function_body("buildStyle"))


# ---- the initialization code exists and is wired up

def test_init_map_is_defined_and_called():
    assert "function initMap(" in APP
    assert len(re.findall(r"\binitMap\(\)", APP)) >= 2, "initMap() is defined but never called"


def test_map_is_created_once_in_the_page_container():
    assert APP.count("new maplibregl.Map(") == 1
    assert 'container:"map"' in map_options()
    assert re.search(r'<div[^>]*\bid="map"', HTML), 'index.html has no element with id="map"'


def test_maplibre_script_and_css_load_before_the_app():
    script = re.search(r'<script[^>]+src="[^"]*maplibre-gl[^"]*\.js"', HTML)
    assert script, "index.html does not load maplibre-gl"
    assert re.search(r"maplibre-gl/\d+\.\d+\.\d+/", script.group(0)), "maplibre-gl script is not pinned to a version"
    assert script.start() < HTML.index('src="app.js"'), "app.js loads before maplibre-gl"
    assert 'href="maplibre.css"' in HTML and (ROOT / "maplibre.css").is_file()


# ---- required configuration

def test_map_constructor_options():
    opts = map_options()
    for key in ("container", "style", "bounds", "minZoom", "maxZoom", "attributionControl", "renderWorldCopies"):
        assert re.search(r"\b%s:" % key, opts), "map option %s is missing" % key
    assert "style:buildStyle()" in opts
    lo, hi = (float(re.search(r"%s:([\d.]+)" % k, opts).group(1)) for k in ("minZoom", "maxZoom"))
    assert 0 <= lo < hi <= 22, "zoom range %s-%s is not sensible" % (lo, hi)
    b = re.search(r"bounds:\[\[(-?[\d.]+),(-?[\d.]+)\],\[(-?[\d.]+),(-?[\d.]+)\]\]", opts)
    assert b, "bounds are not [[west,south],[east,north]]"
    w, s, e, n = map(float, b.groups())
    assert -180 <= w < e <= 180 and -90 <= s < n <= 90, "bounds are out of range or inverted"


def test_default_attribution_is_replaced_by_a_custom_one():
    opts, init = map_options(), function_body("initMap")
    if "attributionControl:false" in opts:
        assert "new maplibregl.AttributionControl(" in init, "attribution is switched off and never added back"
    assert "OpenStreetMap" in init and "Natural Earth" in init
    assert "new maplibregl.NavigationControl(" in init


def test_style_and_tile_endpoints_are_defined():
    style = function_body("buildStyle")
    assert "version:8" in style and "glyphs:GLYPHS" in style
    glyphs = re.search(r'GLYPHS="([^"]+)"', APP)
    assert glyphs and glyphs.group(1).startswith("https://") and "{fontstack}" in glyphs.group(1) and "{range}" in glyphs.group(1)
    assert re.search(r'TILEJSON="https://[^"]+"', APP)
    dem = re.search(r'DEMTILES="([^"]+)"', APP)
    assert dem and all(t in dem.group(1) for t in ("{z}", "{x}", "{y}"))


# ---- sources and layers

def test_style_defines_the_base_sources():
    assert {"neigh", "states", "sborder", "nation", "lakes", "rivers", "roads", "ppoly"} <= style_sources()


def test_style_defines_the_base_layers():
    ids = [i for i, _ in style_layers()]
    assert {"sea", "neigh", "land", "lakes", "rivers", "coast", "ppoly", "ppline", "sb", "cb"} <= set(ids)
    assert len(ids) == len(set(ids)), "duplicate layer ids in the base style"
    assert ("sea", "background") in style_layers()


def test_style_layers_only_use_declared_sources():
    used = set(re.findall(r'source:"(\w+)"', function_body("buildStyle")))
    assert used <= style_sources(), "layers use undeclared sources: %s" % sorted(used - style_sources())


@pytest.mark.parametrize("name", ["extent", "vcs", "parks", "sel", "omt", "dem", "trails"])
def test_runtime_sources_are_added(name):
    assert 'addSource("%s"' % name in APP


def test_every_referenced_source_is_defined_somewhere():
    defined = style_sources() | set(re.findall(r'addSource\("(\w+)"', APP))
    used = set(re.findall(r'source:"(\w+)"', APP))
    assert used <= defined, "layers reference sources that are never defined: %s" % sorted(used - defined)


def test_pin_layer_ids_match_the_layers_created():
    ids = re.search(r"PINIDS=\[(.*?)\]", APP).group(1)
    tiers = int(re.search(r"\bTN=(\d+)", APP).group(1))
    assert re.findall(r'"(\w+)"', ids) == ["pins%d" % i for i in range(tiers)]
    assert '"pins"+t' in APP, "pin layers are no longer created per tier"


def test_hillshade_is_inserted_below_an_existing_layer():
    before = re.search(r'addLayer\(\{id:"hill"[^\n]*?\},"(\w+)"\)', APP)
    assert before, "the hillshade layer is no longer added below another layer"
    assert before.group(1) in {i for i, _ in style_layers()}


# ---- the embedded data the style reads

def inline_entry(name):
    a, b = inline_spans(HTML)[name]
    return json.loads(HTML[a:b])


@pytest.mark.parametrize("entry, prefix", [("geo.json", "GEO"), ("ne.json", "NE")])
def test_embedded_map_data_has_every_key_the_app_reads(entry, prefix):
    keys = set(re.findall(r"\b%s\.(\w+)" % prefix, APP))
    assert keys, "app.js no longer reads %s.*" % prefix
    data = inline_entry(entry)
    for k in sorted(keys):
        assert k in data, "%s has no %r" % (entry, k)
        v = data[k]
        size = len(v.get("features") or v.get("coordinates") or []) if isinstance(v, dict) else len(v)
        assert size > 0, "%s %r is empty" % (entry, k)
