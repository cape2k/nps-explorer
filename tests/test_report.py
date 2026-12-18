"""The shared validator summary (report.py): counts, affected records, exit codes, GitHub annotations."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import report  # noqa: E402
import validate_parks  # noqa: E402

LOCATE = lambda i: i  # issues in these tests are already (dataset, where, id, field, message)


def summary(capsys, errors, warnings, env=None, monkeypatch=None, **kw):
    report.reset()
    report.count("d", kw.pop("n", 10))
    report.finish("tool", errors, warnings, LOCATE, "do this", **kw)
    return capsys.readouterr().out


def test_counts_and_affected_records(capsys):
    errs = [("d", "rows[1]", "ABCD", "acres", "bad"), ("d", "rows[1]", "ABCD", "lat", "bad"), ("e", "x[0]", "", "", "bad")]
    out = summary(capsys, errs, [("d", "rows[4]", "", "", "w")])
    assert "checks 10 | passed 8 | failed 2 | errors 3 | warnings 1" in out  # two rows failed, one of them twice
    assert "d (2 errors, 1 warnings)" in out and "d rows[1] (ABCD) field acres" in out and "next: do this" in out


def test_clean_run_has_no_affected_or_next_lines(capsys):
    out = summary(capsys, [], [("d", "rows[0]", "", "", "w")])
    assert "failed 0" in out and "affected" not in out and "next" not in out


def test_github_annotations_are_escaped(capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    out = summary(capsys, [("d", "rows[1]", "AB,CD", "f", "line1\nline2 100%")], [("d", "rows[2]", "", "", "w")])
    assert "::error title=tool d rows[1]::rows[1] AB,CD field f: line1%0Aline2 100%25" in out
    assert "::warning title=tool::d: 1 warning(s)" in out


def test_step_summary_file_is_written(capsys, monkeypatch, tmp_path):
    f = tmp_path / "s.md"
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(f))
    summary(capsys, [], [])
    assert "| 10 | 10 | 0 | 0 | 0 |" in f.read_text()


def test_validator_exit_code_and_summary_on_bad_data(tmp_path, capsys):
    (tmp_path / "index.html").write_text('<script>var INLINE={"parks.json":{"parks":[["ABCD","X",-100,40,"many",2,"Utah"]],"sb":{},"vc":{}}};</script>')
    assert validate_parks.main(["--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "failed 2" in out and "ABCD" in out and "field acres" in out
