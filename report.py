"""Shared end-of-run summary for the validators (validate_parks.py, validate_geo.py, validate_links.py).

Each validator keeps its own detailed lines and exit code, then calls finish(), which prints one summary in the
same shape everywhere:

    Summary [validate_geo]
      checks 1234 | passed 1230 | failed 4 | errors 5 | warnings 31
      datasets: boundaries (3 errors, 1 warnings), trails (2 errors, 30 warnings)
      affected: boundaries features[3] (ABCD); ...
      next: <what to do>

A "check" is one record (a park row, a feature, a linked record) that was examined. It fails if it has at least
one error; warnings never fail it. Under GitHub Actions (GITHUB_ACTIONS=true) it also writes error and warning
annotations and a table for the run's summary page. Standard library only.
"""
import collections
import os

CHECKED = collections.Counter()   # dataset -> records examined; validators add with count()
ANNOTATIONS = 10                  # GitHub shows only the first 10 of each kind per step


def count(dataset, n=1):
    CHECKED[dataset] += n


def reset():
    CHECKED.clear()


def _esc(text, prop=False):
    text = str(text).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return text.replace(":", "%3A").replace(",", "%2C") if prop else text


def finish(tool, errors, warnings, locate, hint="", checked=None):
    """Print the summary. `locate(issue)` returns (dataset, where, identifier, field, message) for any issue."""
    errs = [locate(i) for i in errors]
    warns = [locate(i) for i in warnings]
    failed = {(d, w) for d, w, *_ in errs}
    total = sum(CHECKED.values()) if checked is None else checked
    total = max(total, len(failed))
    per = collections.OrderedDict()
    for kind, rows in (("errors", errs), ("warnings", warns)):
        for d, *_ in rows:
            per.setdefault(d, {"errors": 0, "warnings": 0})[kind] += 1
    line = "checks %d | passed %d | failed %d | errors %d | warnings %d" % (
        total, total - len(failed), len(failed), len(errs), len(warns))
    print("\nSummary [%s]\n  %s" % (tool, line))
    if per:
        print("  datasets: " + ", ".join("%s (%d errors, %d warnings)" % (d, v["errors"], v["warnings"])
                                          for d, v in per.items()))
    if errs:
        who = ["%s %s%s%s" % (d, w, " (%s)" % i if i else "", " field %s" % f if f else "")
               for d, w, i, f, _ in errs]
        print("  affected: " + "; ".join(dict.fromkeys(who[:8])) + ("; ..." if len(who) > 8 else ""))
        if hint:
            print("  next: " + hint)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        for d, w, i, f, m in errs[:ANNOTATIONS]:
            print("::error title=%s %s::%s" % (_esc(tool, True), _esc("%s %s" % (d, w), True),
                                               _esc("%s%s%s: %s" % (w, " " + i if i else "", " field " + f if f else "", m))))
        for d, v in per.items():
            if v["warnings"]:
                print("::warning title=%s::%s: %d warning(s)" % (_esc(tool, True), _esc(d), v["warnings"]))
        path = os.environ.get("GITHUB_STEP_SUMMARY")
        if path:
            with open(path, "a", encoding="utf-8") as f:
                f.write("### %s\n\n| checks | passed | failed | errors | warnings |\n|---|---|---|---|---|\n"
                        "| %d | %d | %d | %d | %d |\n\n" % (tool, total, total - len(failed), len(failed), len(errs), len(warns)))
