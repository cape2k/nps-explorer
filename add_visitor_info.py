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
import argparse, datetime, json, os, re, sys, urllib.error, urllib.parse, urllib.request

import metadata
from inline_data import default_root, read_text, set_inline, write_text

ROOT = default_root()  # folder with the page; change with --root
PAGE = "index.html"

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


def alert_record(a):
    return {
        "c": clean(a.get("category"), 40),
        "t": clean(a.get("title"), 160),
        "d": clean(a.get("description"), 420),
        "u": str(a.get("url") or ""),
        "l": (a.get("lastIndexedDate") or "")[:10],
    }


def fetch_all(base, path, key, extra=None):
    out, start, limit = [], 0, 50
    while True:
        q = {"limit": limit, "start": start}
        q.update(extra or {})
        req = urllib.request.Request(base.rstrip("/") + "/" + path + "?" + urllib.parse.urlencode(q), headers={"X-Api-Key": key, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = json.load(r)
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
    i = html.index("var INLINE=") + len("var INLINE=")
    codes = {p[0] for p in json.JSONDecoder().raw_decode(html[i:])[0]["parks.json"]["parks"]}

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
        except urllib.error.URLError as e:
            sys.exit("Could not reach the NPS API: %s" % e.reason)

    out = {}
    for p in parks:
        c = str(p.get("parkCode") or "").upper()
        if c in codes:
            out[c] = park_record(p)
    n_alerts = 0
    for al in alerts:
        c = str(al.get("parkCode") or "").upper()
        if c in out:
            out[c]["a"].append(alert_record(al))
            n_alerts += 1
    if not out:
        sys.exit("No parks matched the codes in the page.")
    for r in out.values():
        r["a"].sort(key=lambda x: x["l"], reverse=True)

    snapshot = {"asof": a.asof, "parks": out}
    blob = json.dumps(snapshot, separators=(",", ":"), ensure_ascii=False)
    html, replaced = set_inline(html, "visit.json", blob)
    # Retrieved now when fetched live; for saved responses only the date the caller gave is known.
    retrieved = given_asof or (None if a.parks_json else metadata.utc_now())
    html = metadata.stamp_dataset(html, "visitor-info", snapshot, retrieved_at=retrieved, source_modified=a.source_modified)
    write_text(a.out, html)
    print("Embedded %d of %d units (%d alerts), %d KB, snapshot dated %s -> %s" % (len(out), len(codes), n_alerts, len(blob) // 1024, a.asof, a.out))
    print("Units with no record (card says 'no information in this snapshot'): %d" % (len(codes) - len(out)))


if __name__ == "__main__":
    main()
