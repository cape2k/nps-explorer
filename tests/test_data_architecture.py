"""The park schema matches the stored data, and documented files exist. See docs/data-architecture.md."""
import re
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import features  # noqa: E402


def test_every_park_fits_the_canonical_schema():
    validator = Draft202012Validator(features.read_schema("park.schema.json"))
    records = list(features.park_records(features.load(ROOT)))
    for record in records:
        validator.validate(record)
    assert len(records) == len({r["code"] for r in records})
    assert all(r["state"] not in r.get("otherStates", []) for r in records)


def test_documented_files_exist():
    for doc in [ROOT / "README.md", *(ROOT / "docs").glob("*.md")]:
        text = doc.read_text(encoding="utf-8")
        for name in re.findall(r"\b((?:docs|schema|tests)/[\w.-]+\.(?:md|json|py))\b", text):
            assert (ROOT / name).is_file(), "%s mentions missing %s" % (doc.name, name)
