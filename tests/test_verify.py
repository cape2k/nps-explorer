"""verify.py: stale or unknown freshness warns by default and fails only when strict."""
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import verify  # noqa: E402

TODAY = datetime.date(2026, 12, 17)
META = {"datasets": {}}


def run(visit, strict=False):
    return verify.assess_freshness(visit, META, 30, strict, TODAY)


def test_fresh_snapshot_is_clean():
    ok, lines = run({"asof": "2026-12-15"})
    assert ok and not any(l.startswith(("warning", "FAIL")) for l in lines)


def test_over_a_week_warns_but_passes():
    ok, lines = run({"asof": "2026-12-01"})
    assert ok and any(l.startswith("warning: older than 7 days") for l in lines)


def test_stale_warns_by_default_and_fails_when_strict():
    ok, lines = run({"asof": "2026-10-01"})
    assert ok and any(l.startswith("warning:") and "older than 30" in l for l in lines)
    ok, lines = run({"asof": "2026-10-01"}, strict=True)
    assert not ok and any(l.startswith("FAIL:") for l in lines)


def test_unknown_freshness_warns_by_default_and_fails_when_strict():
    for visit in (None, {}, {"asof": "yesterday"}):
        ok, lines = run(visit)
        assert ok and any(l.startswith("warning:") and "unknown" in l for l in lines), visit
        ok, lines = run(visit, strict=True)
        assert not ok, visit


def test_markdown_summary_lists_checks_warnings_and_failures():
    results = [("Park schema", "ok", "", (5, 5, 0, 1)), ("Python tests", "FAIL", "", None)]
    md = verify.markdown_summary(results, ["warning: stale", "snapshot is 4 days old"], ["Python tests"])
    assert "| Park schema | ok | 5 | 5 | 0 | 1 |" in md
    assert "| Python tests | FAIL | - | - | - | - |" in md
    assert "- warning: stale" in md and "snapshot is 4 days old" not in md
    assert "FAILED: Python tests" in md


def test_warning_ceiling():
    results = [("Geographic data", "ok", "", (10, 10, 0, 5)), ("Dataset relationships", "ok", "", (10, 10, 0, 2))]
    assert verify.ceiling(results, {"Geographic data": 5, "Dataset relationships": 2}) == (False, [])
    bad, lines = verify.ceiling(results, {"Geographic data": 4})
    assert bad and lines[0].startswith("FAIL: Geographic data has 5 warnings")
    bad, lines = verify.ceiling(results, {"Dataset relationships": 3})
    assert not bad and "lower its baseline" in lines[0]
    assert verify.ceiling([("Geographic data", "FAIL", "", None)], {"Geographic data": 1}) == (False, [])
