#!/usr/bin/env python3
"""Embed an NPS visitor-information snapshot (hours, closures, fees, alerts) into the Find a park page.

Live, with your own free key from https://www.nps.gov/subjects/developer/get-started.htm :
    set NPS_API_KEY=xxxx        (PowerShell: $env:NPS_API_KEY="xxxx")
    python add_visitor_info.py
Reads  index.html  (next to this script) and writes the snapshot back into it. A snapshot already
in the page is replaced, so re-running refreshes it.
Override with --root FOLDER, or give the page as the first argument and -o OUT to write a copy.

Offline, from API responses you saved earlier (the JSON body of /parks and /alerts, paged files allowed):
    python add_visitor_info.py --parks-json parks1.json parks2.json --alerts-json alerts1.json

The key is sent in the X-Api-Key header and is never written into the page.
The snapshot is stamped with today's date, and dataset metadata (retrieval time, version, record count;
see docs/dataset-metadata.md) is recorded in the page too. The page shows that date on every park card and warns
when the snapshot is more than a week old, so re-run this script to refresh it.

Each park record that is kept looks like  {"a":[alerts], "h":[hour sets], "f":[entrance fees], "p":[passes]}.
Anything the NPS leaves blank is left out, and the page then says "not listed" instead of guessing.

Standard library only.
"""
import argparse, datetime, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

import metadata
from inline_data import default_root, page_data, read_text, set_inline, write_text

ROOT = default_root()  # folder with the page; change with --root
PAGE = "index.html"

# Units the NPS API files under a different park code: {unit code in the page: NPS code}.
# A unit's own record always wins; these only fill a gap.
ALIASES = {"SEQU": "SEKI", "KICA": "SEKI", "LACH": "NOCA", "ROLA": "NOCA", "NCPC": "NAMA", "NCPE": "NACE", "OBRI": "OBED"}
RETRY_WAITS = (5, 15, 45)  # seconds between attempts

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def clean(s, n):
    s = re.sub(r"<[^>]+>", " ", str(s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def hours_map(h):
    out = {}
    for d in DAYS:
        v = (h or {}).get(d)
        if v:
            out[d] = clean(v, 60)
    return out


def money_list(items):
    out = []
    for f in items or []:
        t, c, d = clean(f.get("title"), 90), f.get("cost"), clean(f.get("description"), 300)
        if t or c not in (None, ""):
            out.append({"t": t, "c": str(c) if c is not None else "", "d": d})
    return out


def park_record(p):
    hs = []
    for oh in p.get("operatingHours") or []:
        o = {"n": clean(oh.get("name"), 80), "d": clean(oh.get("description"), 400), "w": hours_map(oh.get("standardHours")), "x": []}
        for x in oh.get("exceptions") or []:
            o["x"].append({
                "n": clean(x.get("name"), 120),
                "s": (x.get("startDate") or "")[:10],
                "e": (x.get("endDate") or "")[:10],
                "w": hours_map(x.get("exceptionHours")),
            })
        if o["d"] or o["w"] or o["x"]:
            hs.append(o)
    return {"h": hs, "f": money_list(p.get("entranceFees")), "p": money_list(p.get("entrancePasses")), "a": []}


def clean_url(u):
    """The URL if it is a well-formed http(s) address, else "" (the NPS feed has had text pasted into this field)."""
    u = str(u or "").strip()
    ok = re.fullmatch(r"https?://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(:\d+)?([/?#]\S*)?", u)
    return u if ok else ""


def alert_record(a):
    return {
        "c": clean(a.get("category"), 40),
        "t": clean(a.get("title"), 160),
        "d": clean(a.get("description"), 420),
        "u": clean_url(a.get("url")),
        "l": (a.get("lastIndexedDate") or "")[:10],
    }


def get_json(req):
    """Read one API page, retrying network errors, rate limits and server errors."""
    for wait in RETRY_WAITS + (None,):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if wait is None or (e.code < 500 and e.code != 429):
                raise
            why = "HTTP %s" % e.code
        except (OSError, ValueError) as e:  # URLError, timeout, reset, truncated body
            if wait is None:
                raise
            why = str(e)
        print("Request failed (%s); retrying in %d s" % (why, wait), file=sys.stderr)
        time.sleep(wait)


def shrunk(old, new):
    """Reasons the new snapshot looks partial next to the old one; [] if it looks fine."""
    def totals(s):
        parks = (s or {}).get("parks") or {}
        return len(parks), sum(len(r.get("a") or []) for r in parks.values())
    (u0, a0), (u1, a1) = totals(old), totals(new)
    out = []
    if u1 < u0 * 0.9:
        out.append("units fell from %d to %d" % (u0, u1))
    if a1 < a0 * 0.5:
        out.append("alerts fell from %d to %d" % (a0, a1))
    return out


def fetch_all(base, path, key, extra=None):
    out, start, limit = [], 0, 50
    while True:
        q = {"limit": limit, "start": start}
        q.update(extra or {})
        req = urllib.request.Request(base.rstrip("/") + "/" + path + "?" + urllib.parse.urlencode(q), headers={"X-Api-Key": key, "Accept": "application/json", "User-Agent": "nps-explorer"})
        body = get_json(req)
        rows = body.get("data") or []
        out += rows
        total = int(body.get("total") or 0)
        start += limit
        if not rows or start >= total:
            return out


def load_files(paths):
    rows = []
    for p in paths:
        body = json.load(open(p, encoding="utf-8"))
        rows += body.get("data", body) if isinstance(body, dict) else body
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", nargs="?", help="page to read (default ROOT/%s)" % PAGE)
    ap.add_argument("-o", "--out", help="output page (default: update the page in place)")
    ap.add_argument("--root", default=ROOT, help="folder for default input/output (default %s)" % ROOT)
    ap.add_argument("--parks-json", nargs="+")
    ap.add_argument("--alerts-json", nargs="+")
    ap.add_argument("--base", default="https://developer.nps.gov/api/v1")
    ap.add_argument("--allow-shrink", action="store_true", help="save even if far fewer units or alerts came back than last time")
    ap.add_argument("--asof", help="snapshot date (default today); use the date the saved responses were taken")
    ap.add_argument("--source-modified", help="when the NPS says it last changed the data, if known (UTC YYYY-MM-DD)")
    a = ap.parse_args()
    given_asof = a.asof
    a.asof = a.asof or datetime.date.today().isoformat()

    a.html = a.html or os.path.join(a.root, PAGE)
    a.out = a.out or a.html
    if not os.path.exists(a.html):
        sys.exit("Page not found: %s (put it there or pass its path / --root)" % a.html)
    html = read_text(a.html)
    if "var INLINE={" not in html:
        sys.exit("This does not look like the Find a park page.")
    data = page_data(html, os.path.dirname(os.path.abspath(a.html)))
    codes = {p[0] for p in data["parks.json"]["parks"]}

    if a.parks_json:
        parks, alerts = load_files(a.parks_json), load_files(a.alerts_json or [])
    else:
        key = os.environ.get("NPS_API_KEY")
        if not key:
            sys.exit("Set NPS_API_KEY, or pass --parks-json / --alerts-json with saved responses.")
        try:
            parks = fetch_all(a.base, "parks", key)
            alerts = fetch_all(a.base, "alerts", key)
        except urllib.error.HTTPError as e:
            sys.exit("The NPS API refused the request (HTTP %s). %s" % (e.code, "Check that NPS_API_KEY is correct." if e.code in (401, 403) else "Try again later."))
        except (OSError, ValueError) as e:
            sys.exit("Could not reach the NPS API: %s" % getattr(e, "reason", e))

    by_code = {str(p.get("parkCode") or "").upper(): p for p in parks}
    # unit code -> the NPS code its record and alerts come from
    source = {c: c if c in by_code else ALIASES.get(c) for c in codes}
    out = {c: park_record(by_code[s]) for c, s in sorted(source.items()) if s in by_code}
    n_alerts = 0
    for al in alerts:
        api_code = str(al.get("parkCode") or "").upper()
        for c in out:
            if source[c] == api_code:
                out[c]["a"].append(alert_record(al))
                n_alerts += 1
    if not out:
        sys.exit("No parks matched the codes in the page.")
    for r in out.values():
        r["a"].sort(key=lambda x: x["l"], reverse=True)

    snapshot = {"asof": a.asof, "parks": out}
    why = shrunk(data.get("visit.json"), snapshot)
    if why and not a.allow_shrink:
        sys.exit("Not saved, the response looks partial: %s. Re-run later, or pass --allow-shrink." % "; ".join(why))
    blob = json.dumps(snapshot, separators=(",", ":"), ensure_ascii=False)
    html, replaced = set_inline(html, "visit.json", blob)
    # Retrieved now when fetched live; for saved responses only the date the caller gave is known.
    retrieved = given_asof or (None if a.parks_json else metadata.utc_now())
    html = metadata.stamp_dataset(html, "visitor-info", snapshot, retrieved_at=retrieved, source_modified=a.source_modified)
    write_text(a.out, html)
    print("Embedded %d of %d units (%d alerts), %d KB, snapshot dated %s -> %s" % (len(out), len(codes), n_alerts, len(blob) // 1024, a.asof, a.out))
    missing = sorted(codes - set(out))
    print("Units with no record (card says 'no information in this snapshot'): %d %s" % (len(missing), " ".join(missing)))


if __name__ == "__main__":
    main()
