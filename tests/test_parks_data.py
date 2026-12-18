"""The park dataset lives in data/parks.json, not in index.html. See docs/data-architecture.md."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import inline_data  # noqa: E402
from inline_data import inline_spans, page_data, read_text  # noqa: E402

FILE = ROOT / "data" / "parks.json"
HTML = read_text(str(ROOT / "index.html"))
APP = read_text(str(ROOT / "app.js"))


def test_parks_are_in_their_own_file_not_the_page():
    assert "parks.json" not in inline_spans(HTML)
    data = json.loads(FILE.read_text(encoding="utf-8"))
    assert set(data) >= {"parks", "vc", "sb"} and data["parks"]
    assert page_data(HTML, ROOT)["parks.json"] == data


def test_every_record_keeps_its_shape():
    data = json.loads(FILE.read_text(encoding="utf-8"))
    codes = [p[0] for p in data["parks"]]
    assert len(codes) == len(set(codes)) == 452
    assert all(len(p) >= 7 and len(p[0]) == 4 for p in data["parks"])
    assert set(data["vc"]) <= set(codes) and set(data.get("info", {})) <= set(codes)


def test_metadata_still_describes_the_file():
    from metadata import META_KEY, problems, stale
    data = page_data(HTML, ROOT)
    meta = data.pop(META_KEY)
    assert problems(meta, data) == [] and stale(meta, data) == []
    assert meta["datasets"]["parks"]["recordCount"] == len(data["parks.json"]["parks"])


def test_app_fetches_the_file_and_reports_failures():
    assert 'fetch("data/"+u' in APP and 'fetchLocal("parks.json")' in APP
    for text in ("could not be downloaded", "could not be loaded (error", "could not be read", "is incomplete",
                 "opened as a file"):
        assert text in APP
    assert "park list could not be loaded" in APP  # the list says so too


def test_an_embedded_entry_wins_over_the_file(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "parks.json").write_text('{"parks":[["FILE","F",0,0,1,0,"Utah"]],"vc":{},"sb":{}}')
    page = '<script>var INLINE={"parks.json":{"parks":[["PAGE","P",0,0,1,0,"Utah"]],"vc":{},"sb":{}}};</script>'
    assert page_data(page, tmp_path)["parks.json"]["parks"][0][0] == "PAGE"
    assert page_data('<script>var INLINE={};</script>', tmp_path)["parks.json"]["parks"][0][0] == "FILE"


def test_missing_and_broken_files_are_reported(tmp_path):
    page = '<script>var INLINE={};</script>'
    assert "parks.json" not in page_data(page, tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "parks.json").write_text("{broken")
    with pytest.raises(ValueError, match=r"data/parks.json is not valid JSON"):
        page_data(page, tmp_path)


@pytest.mark.parametrize("damage, text", [("delete", "missing data entry parks.json"), ("break", "not valid JSON")])
def test_check_py_fails_on_a_missing_or_broken_file(tmp_path, damage, text):
    for name in ("index.html", "app.js", "styles.css"):
        shutil.copy(ROOT / name, tmp_path / name)
    (tmp_path / "data").mkdir()
    if damage == "break":
        (tmp_path / "data" / "parks.json").write_text("{broken")
    r = subprocess.run([sys.executable, str(ROOT / "check.py"), "--root", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 1 and text in r.stdout + r.stderr


def test_dumps_external_round_trips():
    data = json.loads(FILE.read_text(encoding="utf-8"))
    assert json.loads(inline_data.dumps_external(data)) == data
