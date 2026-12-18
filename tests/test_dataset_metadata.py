"""Dataset metadata: format rules, versioning, integration with the updater scripts. See docs/dataset-metadata.md."""
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import features  # noqa: E402
import metadata  # noqa: E402
from inline_data import inline_spans, read_text  # noqa: E402

PAGE = ('<script>var INLINE={"parks.json":{"parks":[["ABCD","Test Park",-100.0,40.0,100,2,"Utah"]]},'
        '"ne.json":{"parks":[],"roads":[1]}};</script>\n')
T1, T2 = "2026-03-01T10:00:00Z", "2026-03-01T11:00:00Z"


def inline(html):
    return {k: json.loads(html[a:b]) for k, (a, b) in inline_spans(html).items()}


def meta_of(html):
    return inline(html)[metadata.META_KEY]


def stamped(**kw):
    kw.setdefault("now", T1)
    html = PAGE
    return metadata.stamp_dataset(html, "parks", inline(html)["parks.json"], **kw)


# --- the real page -------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def page():
    return inline(read_text(str(ROOT / "index.html")))


def test_page_metadata_is_valid_and_current(page):
    meta = page[metadata.META_KEY]  # missing: run python metadata.py init
    rest = {k: v for k, v in page.items() if k != metadata.META_KEY}
    assert metadata.problems(meta, rest) == []
    assert metadata.stale(meta, rest) == [], "data changed since stamping: python metadata.py stamp <id>"


def test_page_metadata_fits_the_json_schema(page):
    schema = json.loads((ROOT / "schema" / "dataset-metadata.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(page[metadata.META_KEY])


def test_every_registered_dataset_is_described(page):
    assert set(page[metadata.META_KEY]["datasets"]) >= set(metadata.REGISTRY)


def test_existing_readers_are_unaffected(page):
    assert page["visit.json"]["asof"]  # the app still reads the snapshot date from here
    assert len(list(features.park_records(features.load(ROOT)))) == len(page["parks.json"]["parks"])


# --- stamping ------------------------------------------------------------------------------------------------

def test_stamp_records_all_fields():
    e = meta_of(stamped(retrieved_at="2026-02-28", source_modified="2026-02-20"))["datasets"]["parks"]
    assert e["version"] == "2026.03.01" and e["recordCount"] == 1 and e["path"] == ["parks"]
    assert (e["retrievedAt"], e["lastUpdated"], e["sourceModified"]) == ("2026-02-28", T1, "2026-02-20")
    assert e["source"] == {"name": "National Park Service"} and len(e["sha256"]) == 64


def test_retrieval_update_and_source_dates_are_separate_and_unknown_is_not_invented():
    e = meta_of(stamped())["datasets"]["parks"]
    assert e["retrievedAt"] is None and "sourceModified" not in e and e["lastUpdated"] == T1


def test_version_changes_only_with_content():
    html = stamped()
    data = inline(html)["parks.json"]
    again = metadata.stamp_dataset(html, "parks", data, retrieved_at=T1, now=T2)
    e = meta_of(again)["datasets"]["parks"]
    assert e["version"] == "2026.03.01" and e["lastUpdated"] == T2  # same content: same version, newer update time
    data["parks"].append(["WXYZ", "Other", -101.0, 41.0, 5, 2, "Utah"])
    v2 = metadata.stamp_dataset(again, "parks", data, now=T2)
    assert meta_of(v2)["datasets"]["parks"]["version"] == "2026.03.01.1"
    data["parks"].append(["QRST", "Third", -102.0, 42.0, 5, 2, "Utah"])
    v3 = metadata.stamp_dataset(v2, "parks", data, now=T2)
    assert meta_of(v3)["datasets"]["parks"]["version"] == "2026.03.01.2"
    data["parks"].pop()
    v4 = metadata.stamp_dataset(v3, "parks", data, now="2026-03-02T01:00:00Z")
    assert meta_of(v4)["datasets"]["parks"]["version"] == "2026.03.02"


def test_source_modified_is_not_carried_over_from_an_older_update():
    html = stamped(source_modified="2026-02-20")
    data = inline(html)["parks.json"]
    data["parks"].append(["WXYZ", "Other", -101.0, 41.0, 5, 2, "Utah"])
    e = meta_of(metadata.stamp_dataset(html, "parks", data, now=T2))["datasets"]["parks"]
    assert "sourceModified" not in e


def test_stamp_changes_nothing_else_in_the_page():
    before = inline(PAGE)
    after = inline(stamped())
    assert {k: v for k, v in after.items() if k != metadata.META_KEY} == before
    assert stamped().startswith(PAGE.split("var INLINE={")[0])


def test_stamp_rejects_unknown_dataset_and_bad_times():
    with pytest.raises(ValueError):
        metadata.stamp_dataset(PAGE, "nope", {})
    with pytest.raises(ValueError):
        stamped(retrieved_at="yesterday")


def test_init_uses_only_what_the_page_knows():
    page = PAGE.replace('"ne.json"', '"visit.json":{"asof":"2026-02-27","parks":{"ABCD":{}}},"ne.json"')
    ds = meta_of(metadata.init_page(page, now=T1))["datasets"]
    assert ds["visitor-info"]["retrievedAt"] == ds["visitor-info"]["lastUpdated"] == "2026-02-27"
    assert ds["visitor-info"]["version"] == "2026.02.27"
    assert ds["parks"]["retrievedAt"] is None and ds["parks"]["lastUpdated"] is None
    assert "trails" not in ds  # nothing in the page to describe
    assert metadata.init_page(metadata.init_page(page, now=T1), now=T2) == metadata.init_page(page, now=T1)


# --- validation ----------------------------------------------------------------------------------------------

def entry_problems(mutate, **stamp):
    html = stamped(**stamp)
    meta = meta_of(html)
    mutate(meta["datasets"]["parks"])
    data = {k: v for k, v in inline(html).items() if k != metadata.META_KEY}
    return metadata.problems(meta, data, now=T2)


def test_valid_entry_has_no_problems():
    assert entry_problems(lambda e: None, retrieved_at="2026-02-28", source_modified="2026-02-20") == []


@pytest.mark.parametrize("mutate, text", [
    (lambda e: e.pop("version"), "missing version"),
    (lambda e: e.update(version="v1"), "version"),
    (lambda e: e.update(extra=1), "unknown field"),
    (lambda e: e.update(sha256="abc"), "sha256"),
    (lambda e: e.update(source={"url": "https://x.org"}), "source"),
    (lambda e: e.update(source={"name": "N", "url": "ftp://x"}), "source.url"),
    (lambda e: e.update(retrievedAt="2026-13-01"), "retrievedAt"),
    (lambda e: e.update(lastUpdated="2026-03-01 10:00"), "lastUpdated"),
    (lambda e: e.update(retrievedAt="2026-03-02T00:00:00Z"), "earlier than retrievedAt"),
    (lambda e: e.update(retrievedAt="2026-02-01", sourceModified="2026-02-02"), "sourceModified is later"),
    (lambda e: e.update(lastUpdated="2030-01-01T00:00:00Z"), "future"),
    (lambda e: e.update(recordCount=7), "recordCount"),
    (lambda e: e.update(recordCount=-1), "recordCount"),
    (lambda e: e.update(inlineKey="missing.json"), "not in the page"),
])
def test_problems_are_reported(mutate, text):
    found = entry_problems(mutate)
    assert any(text in p for p in found), found


def test_problems_rejects_a_malformed_document():
    assert metadata.problems([]) and metadata.problems({"schemaVersion": 2, "datasets": {}})


def test_stale_detects_data_edited_without_restamping():
    html = stamped()
    data = inline(html)
    meta = data.pop(metadata.META_KEY)
    assert metadata.stale(meta, data) == []
    data["parks.json"]["parks"][0][4] = 999
    assert metadata.stale(meta, data) == ["parks"]


# --- updater scripts -----------------------------------------------------------------------------------------

def run(script, root, *args):
    r = subprocess.run([sys.executable, str(ROOT / script), "--root", str(root), *args],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


def check_page(root, did):
    data = inline(read_text(str(root / "index.html")))
    meta = data.pop(metadata.META_KEY)
    assert metadata.problems(meta, data) == [] and metadata.stale(meta, data) == []
    return meta["datasets"][did], data


def test_add_visitor_info_stamps_saved_responses(tmp_path):
    (tmp_path / "index.html").write_text(PAGE, encoding="utf-8")
    (tmp_path / "p.json").write_text('{"data":[{"parkCode":"abcd","operatingHours":[],"entranceFees":[],"entrancePasses":[]}]}')
    (tmp_path / "a.json").write_text('{"data":[]}')
    args = ("--parks-json", str(tmp_path / "p.json"), "--alerts-json", str(tmp_path / "a.json"))
    run("add_visitor_info.py", tmp_path, *args, "--asof", "2026-01-02", "--source-modified", "2026-01-01")
    e, data = check_page(tmp_path, "visitor-info")
    assert data["visit.json"]["asof"] == "2026-01-02"  # existing readers see the same data as before
    assert (e["retrievedAt"], e["sourceModified"], e["recordCount"]) == ("2026-01-02", "2026-01-01", 1)
    run("add_visitor_info.py", tmp_path, *args)  # saved responses, no date given: retrieval time unknown
    assert check_page(tmp_path, "visitor-info")[0]["retrievedAt"] is None


def test_add_trails_records_oldest_retrieval_from_the_files(tmp_path):
    (tmp_path / "index.html").write_text(PAGE, encoding="utf-8")
    (tmp_path / "app.js").write_text('var TRL={"abcd":3};', encoding="utf-8")
    (tmp_path / "routes").mkdir()
    line = {"type": "Feature", "properties": {}, "geometry": {"type": "LineString", "coordinates": [[-100, 40], [-99, 41]]}}
    (tmp_path / "routes" / "ABCD.geojson").write_text(json.dumps(
        {"type": "FeatureCollection", "features": [line], "retrievedAt": "2026-01-05T08:00:00Z", "sourceUrl": "https://x"}))
    run("add_trails.py", tmp_path)
    e, data = check_page(tmp_path, "trails")
    assert e["retrievedAt"] == "2026-01-05T08:00:00Z" and e["recordCount"] == 1 and "sourceModified" not in e
    assert data["trails.json"]["features"][0]["properties"] == {"c": "ABCD"}
    run("add_trails.py", tmp_path, "--retrieved", "2026-01-06")  # explicit value wins
    assert check_page(tmp_path, "trails")[0]["retrievedAt"] == "2026-01-06"


def test_add_trails_without_retrieval_info_records_unknown(tmp_path):
    (tmp_path / "index.html").write_text(PAGE, encoding="utf-8")
    (tmp_path / "app.js").write_text('var TRL={"abcd":3};', encoding="utf-8")
    (tmp_path / "routes").mkdir()
    line = {"type": "Feature", "properties": {}, "geometry": {"type": "LineString", "coordinates": [[-100, 40], [-99, 41]]}}
    (tmp_path / "routes" / "ABCD.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [line]}))
    run("add_trails.py", tmp_path)
    assert check_page(tmp_path, "trails")[0]["retrievedAt"] is None


def test_add_boundaries_stamps_only_the_unit_polygons(tmp_path):
    (tmp_path / "index.html").write_text(PAGE, encoding="utf-8")
    ring = [[-100.0, 40.0], [-99.99, 40.0], [-99.99, 40.01], [-100.0, 40.01], [-100.0, 40.0]]
    (tmp_path / "nps-boundary.json").write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"UNIT_CODE": "ABCD"}, "geometry": {"type": "Polygon", "coordinates": [ring]}}]}))
    run("add_boundaries.py", tmp_path, "--retrieved", "2026-01-03")
    e, data = check_page(tmp_path, "boundaries")
    assert e["retrievedAt"] == "2026-01-03" and e["recordCount"] == 1 and e["path"] == ["parks"]
    assert data["ne.json"]["roads"] == [1]  # the basemap layers are untouched
