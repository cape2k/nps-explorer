#!/usr/bin/env python3
"""Run every development and data check with one command; exit 1 if any fails.

    python3 verify.py                 # everything
    python3 verify.py --skip-browser  # leave out the Playwright browser tests (no browser install needed)
    python3 verify.py --fast          # data checks only, no pytest

Runs, in order: pytest, JavaScript syntax (node check-js.mjs), check.py (page data and styles), validate_parks.py,
validate_geo.py, validate_links.py, and a freshness check of the visitor-information snapshot. Data integrity
failures exit 1, and so does a validator whose warning count rises above validation-baseline.json. Stale (over --max-age days), missing or unreadable freshness only warns, unless
--strict-freshness or NPS_STRICT_FRESHNESS=1 makes it an error. Each step's output is shown only
when it fails. A missing `node` skips the JS step with a note. Standard library only, apart from what the
steps themselves need (see requirements-test.txt).
"""
import argparse, datetime, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

import metadata
from inline_data import inline_spans, read_text

ROOT = Path(__file__).resolve().parent
BROWSER_TESTS = ["--ignore=tests/test_app.py", "--ignore=tests/test_map_init.py"]


def assess_freshness(visit, meta, max_age, strict=False, today=None):
    """(ok, lines). A missing, unreadable, or stale (older than max_age days) visitor snapshot is a warning, and an
    error only when strict. Older than 7 days always warns (the page warns visitors too)."""
    today = today or datetime.datetime.now(datetime.timezone.utc).date()
    lines, ok = [], True

    def problem(msg):
        nonlocal ok
        if strict:
            ok = False
        lines.append(("FAIL: " if strict else "warning: ") + msg)

    try:
        asof = datetime.date.fromisoformat(visit["asof"]) if visit else None
    except (KeyError, TypeError, ValueError):
        asof = None
        problem("visit.json has no readable asof date (freshness unknown)")
    if not visit:
        problem("visit.json is missing (freshness unknown)")
    elif asof:
        age = (today - asof).days
        lines.append("visitor info snapshot %s is %d day(s) old" % (asof, age))
        if age > max_age:
            problem("visitor info is older than %d days; run add_visitor_info.py" % max_age)
        elif age > 7:
            lines.append("warning: older than 7 days; the page warns visitors")
    if meta is None:
        lines.append("warning: no dataset metadata; run python3 metadata.py init")
    else:
        for did, e in sorted(meta["datasets"].items()):
            if e["retrievedAt"] is None:
                lines.append("note: %s retrieval time not recorded" % did)
    return ok, lines


def freshness(max_age, strict=False):
    html = read_text(str(ROOT / "index.html"))
    spans = inline_spans(html)
    load = lambda k: json.loads(html[slice(*spans[k])]) if k in spans else None
    ok, lines = assess_freshness(load("visit.json"), load(metadata.META_KEY), max_age, strict)
    meta = load(metadata.META_KEY)
    if meta is not None:
        rest = {k: load(k) for k in spans if k != metadata.META_KEY}
        for did in metadata.stale(meta, rest):
            lines.append("warning: %s changed since stamped; run python3 metadata.py stamp %s" % (did, did))
    return ok, lines


def counts(out):
    """(checks, passed, failed, warnings) from a step's output: the report.py summary line or pytest's last line."""
    m = re.search(r"checks (\d+) \| passed (\d+) \| failed (\d+) \| errors \d+ \| warnings (\d+)", out)
    if m:
        return tuple(int(x) for x in m.groups())
    n = {k: int(v) for v, k in re.findall(r"(\d+) (passed|failed|error|errors|warnings?)\b", out.splitlines()[-1] if out else "")}
    ok, bad = n.get("passed", 0), n.get("failed", 0) + n.get("error", 0) + n.get("errors", 0)
    return (ok + bad, ok, bad, n.get("warning", 0) + n.get("warnings", 0)) if ok + bad else None


def ceiling(results, baseline):
    """(failed, lines). A validator whose warning count is above its baseline fails; below it, a note says to lower it."""
    counts_by_name = {name: c for name, _, _, c in results if c}
    failed, lines = False, []
    for name, limit in sorted(baseline.items()):
        c = counts_by_name.get(name)
        if not c:
            continue
        if c[3] > limit:
            failed = True
            lines.append("FAIL: %s has %d warnings, above the baseline of %d (validation-baseline.json)" % (name, c[3], limit))
        elif c[3] < limit:
            lines.append("note: %s is down to %d warnings; lower its baseline from %d" % (name, c[3], limit))
    return failed, lines


def markdown_summary(results, lines, failed):
    """The summary as a Markdown table for the GitHub Actions run page."""
    rows = ["| Check | Status | Checks | Passed | Failed | Warnings |", "|---|---|---|---|---|---|"]
    for name, status, _, c in results:
        rows.append("| %s | %s | %s |" % (name, status, " | ".join(str(x) for x in (c or ("-",) * 4))))
    out = ["### Validation", ""] + rows + [""]
    notes = [l for l in lines if l.startswith(("warning", "FAIL", "note"))]
    if notes:
        out += ["**Freshness**", ""] + ["- " + l for l in notes] + [""]
    out.append("**FAILED: %s**" % ", ".join(failed) if failed else "All checks passed.")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fast", action="store_true", help="skip pytest")
    ap.add_argument("--skip-browser", action="store_true", help="pytest without the Playwright browser tests")
    ap.add_argument("--max-age", type=int, default=30, help="days before a visitor snapshot counts as stale (default 30)")
    ap.add_argument("--strict-freshness", action="store_true",
                    default=os.environ.get("NPS_STRICT_FRESHNESS", "").lower() in ("1", "true", "yes"),
                    help="fail, not warn, when the snapshot is stale, missing or unreadable (or set NPS_STRICT_FRESHNESS=1)")
    a = ap.parse_args()
    py = sys.executable
    steps = []
    if not a.fast:
        steps.append(("Python tests", [py, "-m", "pytest", "-q", "tests"] + (BROWSER_TESTS if a.skip_browser else [])))
    if shutil.which("node"):
        steps.append(("JavaScript syntax", ["node", "check-js.mjs"]))
    steps += [("Page integrity", [py, "check.py"]), ("Park schema", [py, "validate_parks.py"]), ("Geographic data", [py, "validate_geo.py"]),
              ("Dataset relationships", [py, "validate_links.py"])]
    results = []
    if not shutil.which("node"):
        results.append(("JavaScript syntax", "SKIP", "node not installed", None))
    for name, cmd in steps:
        print("-> %s ..." % name, flush=True)
        t = time.time()
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        out = (r.stdout + r.stderr).strip()
        results.append((name, "ok" if r.returncode == 0 else "FAIL", "%.1fs" % (time.time() - t), counts(out)))
        notes = [l for l in out.splitlines() if l.startswith("::")]  # GitHub annotations are always passed on
        if r.returncode:
            print("\n".join(l for l in out.splitlines() if not l.startswith("::")) + "\n")
        if notes:
            print("\n".join(notes))
    print("-> Freshness ...", flush=True)
    try:
        ok, lines = freshness(a.max_age, a.strict_freshness)
    except Exception as e:  # unreadable page etc.
        ok, lines = False, ["could not check: %s" % e]
    nwarn = sum(l.startswith("warning") for l in lines)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        for l in lines:
            if l.startswith(("warning", "FAIL")):
                print("::%s title=Freshness::%s" % ("error" if l.startswith("FAIL") else "warning", l.split(": ", 1)[1]))
    results.append(("Freshness", "ok" if ok else "FAIL", "", (2, 2 if ok else 1, 0 if ok else 1, nwarn)))
    print("\n".join("   " + l for l in lines))
    baseline_file = ROOT / "validation-baseline.json"
    if baseline_file.is_file():
        bad, extra = ceiling(results, json.loads(baseline_file.read_text(encoding="utf-8")))
        results.append(("Warning ceiling", "FAIL" if bad else "ok", "", None))
        print("\n".join("   " + l for l in extra))
        lines += extra
        if os.environ.get("GITHUB_ACTIONS") == "true":
            for l in extra:
                if l.startswith("FAIL"):
                    print("::error title=Warning ceiling::" + l.split(": ", 1)[1])
    print("\nSummary")
    print("  %-24s %-5s %8s %7s %7s %5s  %s" % ("check", "", "checks", "passed", "failed", "warn", "time"))
    for name, status, note, c in results:
        print("  %-24s %-5s %8s %7s %7s %5s  %s" % ((name, status) + (tuple(c) if c else ("-",) * 4) + (note,)))
    known = [c for *_, c in results if c]
    print("  %-24s %-5s %8d %7d %7d %5d" % (("total", "") + tuple(sum(c[i] for c in known) for i in range(4))))
    failed = [r[0] for r in results if r[1] == "FAIL"]
    print("\n%s" % ("FAILED: " + ", ".join(failed) if failed else "All checks passed."))
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(markdown_summary(results, lines, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
