#!/usr/bin/env python3
"""Dataset metadata for the page's INLINE data: where each dataset came from, when, and which version it is.

The metadata lives in the page as one more INLINE entry, "meta.json". The app ignores it. Format and rules:
docs/dataset-metadata.md and schema/dataset-metadata.schema.json.

Updater scripts call stamp_dataset() after they write a dataset. For a dataset without an updater, or to
record what is already in the page:

    python metadata.py init                 # add entries for datasets that have none yet
    python metadata.py stamp parks          # re-stamp one dataset after editing it by hand
    python metadata.py show                 # print a table
    python metadata.py check                # validate; exit 1 on errors

Options for stamp/init: --root FOLDER, --retrieved TIME, --source-modified TIME (UTC, YYYY-MM-DD or
YYYY-MM-DDTHH:MM:SSZ). Standard library only.
"""
import argparse
import datetime
import hashlib
import json
import re
import sys

from inline_data import default_root, inline_spans, read_text, set_inline, write_text

META_KEY = "meta.json"
SCHEMA_VERSION = 1

# What the page can describe. "path" picks the part of INLINE[inlineKey] that the dataset is.
REGISTRY = {
    "parks": {"name": "NPS units", "inlineKey": "parks.json", "path": ["parks"],
              "source": {"name": "National Park Service"}},
    "visitor-info": {"name": "Visitor information: hours, fees, passes, alerts", "inlineKey": "visit.json",
                     "path": ["parks"],
                     "source": {"name": "National Park Service API", "url": "https://developer.nps.gov/api/v1"}},
    "boundaries": {"name": "Unit boundaries", "inlineKey": "ne.json", "path": ["parks"],
                   "source": {"name": "National Park Service, Land Resources Division",
                              "url": "https://public-nps.opendata.arcgis.com"}},
    "trails": {"name": "National trail routes", "inlineKey": "trails.json", "path": ["features"],
               "source": {"name": "National Park Service, National Trails System",
                          "url": "https://public-nps.opendata.arcgis.com"}},
}

_TIME = re.compile(r"\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}Z)?")
_VERSION = re.compile(r"(\d{4}\.\d{2}\.\d{2})(?:\.(\d+))?")
_SHA = re.compile(r"[0-9a-f]{64}")
REQUIRED = ("name", "inlineKey", "source", "version", "retrievedAt", "lastUpdated", "sha256")
OPTIONAL = ("path", "sourceModified", "recordCount")


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(text):
    """UTC datetime for YYYY-MM-DD (midnight) or YYYY-MM-DDTHH:MM:SSZ; ValueError otherwise."""
    if not isinstance(text, str) or not _TIME.fullmatch(text):
        raise ValueError("not YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ: %r" % (text,))
    fmt = "%Y-%m-%dT%H:%M:%SZ" if "T" in text else "%Y-%m-%d"
    return datetime.datetime.strptime(text, fmt)


def select(value, path):
    for step in path or []:
        value = value[step]
    return value


def digest(selected):
    """SHA-256 of the dataset's canonical JSON, so formatting of the page never changes it."""
    text = json.dumps(selected, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def next_version(previous, same_content, now):
    """Calendar version YYYY.MM.DD, with .N added for a second or later content change on one day."""
    if previous and same_content:
        return previous["version"]
    day = now[:10].replace("-", ".")
    m = _VERSION.fullmatch((previous or {}).get("version", ""))
    if m and m.group(1) == day:
        return "%s.%d" % (day, int(m.group(2) or 0) + 1)
    return day


def read_meta(html):
    spans = inline_spans(html)
    if META_KEY in spans:
        return json.loads(html[slice(*spans[META_KEY])])
    return {"schemaVersion": SCHEMA_VERSION, "datasets": {}}


def stamp_dataset(html, dataset_id, value, retrieved_at=None, source_modified=None, now=None, last_updated="now"):
    """Return `html` with the metadata entry for `dataset_id` refreshed from `value`.

    value            the whole INLINE value the dataset lives in (for example INLINE["ne.json"])
    retrieved_at     when the data was fetched from its source; None records "unknown"
    source_modified  when the source says it published or changed the data; None leaves it out
    The entry's lastUpdated is `now` (default: the current UTC time): the last successful update here.
    Only init passes last_updated (a time, or None for "not recorded").
    """
    if dataset_id not in REGISTRY:
        raise ValueError("unknown dataset %r; known: %s" % (dataset_id, ", ".join(sorted(REGISTRY))))
    spec = REGISTRY[dataset_id]
    now = now or utc_now()
    updated = now if last_updated == "now" else last_updated
    for t in (retrieved_at, source_modified, now, updated):
        if t is not None:
            parse_time(t)
    meta = read_meta(html)
    previous = meta["datasets"].get(dataset_id)
    selected = select(value, spec["path"])
    sha = digest(selected)
    entry = {"name": spec["name"], "inlineKey": spec["inlineKey"], "path": list(spec["path"]),
             "source": dict(spec["source"]),
             "version": next_version(previous, previous is not None and previous.get("sha256") == sha, updated or now),
             "retrievedAt": retrieved_at, "lastUpdated": updated}
    if source_modified is not None:
        entry["sourceModified"] = source_modified
    if hasattr(selected, "__len__"):
        entry["recordCount"] = len(selected)
    entry["sha256"] = sha
    meta["datasets"][dataset_id] = entry
    html, _ = set_inline(html, META_KEY, json.dumps(meta, separators=(",", ":"), ensure_ascii=False))
    return html


def problems(meta, data=None, now=None):
    """List what is wrong with `meta` (the INLINE["meta.json"] value). With `data` (all INLINE values), also
    check that every entry points at real data and that recordCount matches."""
    out = []
    if not isinstance(meta, dict) or meta.get("schemaVersion") != SCHEMA_VERSION or not isinstance(meta.get("datasets"), dict):
        return ["meta.json must be an object with schemaVersion %d and a datasets object" % SCHEMA_VERSION]
    limit = parse_time(now or utc_now()) + datetime.timedelta(days=1)
    for did, e in sorted(meta["datasets"].items()):
        bad = lambda msg, did=did: out.append("%s: %s" % (did, msg))
        if not isinstance(e, dict):
            bad("entry must be an object")
            continue
        for k in REQUIRED:
            if k not in e:
                bad("missing %s" % k)
        for k in sorted(set(e) - set(REQUIRED) - set(OPTIONAL)):
            bad("unknown field %s" % k)
        for k in ("name", "inlineKey"):
            if k in e and not (isinstance(e[k], str) and e[k]):
                bad("%s must be a non-empty string" % k)
        src = e.get("source")
        if "source" in e:
            if not (isinstance(src, dict) and isinstance(src.get("name"), str) and src["name"]
                    and set(src) <= {"name", "url"}):
                bad("source must be {name, url?} with a non-empty name")
            elif "url" in src and not (isinstance(src["url"], str) and re.match(r"https?://\S+$", src["url"])):
                bad("source.url must be an http(s) address")
        if "version" in e and not (isinstance(e["version"], str) and _VERSION.fullmatch(e["version"])):
            bad("version %r is not YYYY.MM.DD or YYYY.MM.DD.N" % (e["version"],))
        if "sha256" in e and not (isinstance(e["sha256"], str) and _SHA.fullmatch(e["sha256"])):
            bad("sha256 must be 64 lowercase hex digits")
        if "path" in e and not (isinstance(e["path"], list) and all(isinstance(p, str) for p in e["path"])):
            bad("path must be a list of strings")
        if "recordCount" in e and not (isinstance(e["recordCount"], int) and not isinstance(e["recordCount"], bool)
                                       and e["recordCount"] >= 0):
            bad("recordCount must be a non-negative integer")
        times = {}
        for k in ("retrievedAt", "lastUpdated", "sourceModified"):
            if k not in e or (e[k] is None and k != "sourceModified"):
                continue  # null means unknown, and is allowed for retrievedAt and lastUpdated
            try:
                times[k] = parse_time(e[k])
            except ValueError as err:
                bad("%s %s" % (k, err))
                continue
            if times[k] > limit:
                bad("%s %s is in the future" % (k, e[k]))
        if "retrievedAt" in times and "lastUpdated" in times and times["lastUpdated"] < times["retrievedAt"]:
            bad("lastUpdated is earlier than retrievedAt")
        if "sourceModified" in times and "retrievedAt" in times and times["sourceModified"] > times["retrievedAt"]:
            bad("sourceModified is later than retrievedAt: the source cannot change after it was retrieved")
        if data is not None and isinstance(e.get("inlineKey"), str):
            try:
                selected = select(data[e["inlineKey"]], e.get("path"))
            except (KeyError, IndexError, TypeError):
                bad("points at data that is not in the page (%s %s)" % (e["inlineKey"], e.get("path") or []))
                continue
            if "recordCount" in e and hasattr(selected, "__len__") and e["recordCount"] != len(selected):
                bad("recordCount %s, but the data has %d records" % (e["recordCount"], len(selected)))
    return out


def stale(meta, data):
    """Dataset ids whose data no longer matches the stored sha256: edited without re-stamping."""
    out = []
    for did, e in sorted(meta.get("datasets", {}).items()):
        try:
            if digest(select(data[e["inlineKey"]], e.get("path"))) != e["sha256"]:
                out.append(did)
        except (KeyError, IndexError, TypeError):
            pass  # reported by problems()
    return out


def init_page(html, now=None):
    """Add an entry for every registered dataset that has none, from what the page already holds.
    Times the page never recorded stay null; visitor info has its snapshot date (its asof)."""
    spans = inline_spans(html)
    meta = read_meta(html)
    todo = {did: json.loads(html[slice(*spans[spec["inlineKey"]])]) for did, spec in REGISTRY.items()
            if did not in meta["datasets"] and spec["inlineKey"] in spans}  # read first: stamping shifts offsets
    for did, value in todo.items():
        taken = value.get("asof") if did == "visitor-info" else None
        html = stamp_dataset(html, did, value, retrieved_at=taken, now=now, last_updated=taken)
    return html


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["init", "stamp", "show", "check"])
    ap.add_argument("dataset", nargs="?", help="dataset id for stamp: " + ", ".join(sorted(REGISTRY)))
    ap.add_argument("--root", default=default_root(), help="folder with index.html")
    ap.add_argument("--retrieved", help="when the data was fetched from its source (UTC)")
    ap.add_argument("--source-modified", help="when the source published or changed it (UTC)")
    a = ap.parse_args(argv)
    path = a.root.rstrip("/\\") + "/index.html"
    html = read_text(path)
    if a.command in ("init", "stamp"):
        if a.command == "init":
            new = init_page(html)
        else:
            if a.dataset not in REGISTRY:
                sys.exit("stamp needs a dataset id: " + ", ".join(sorted(REGISTRY)))
            spans = inline_spans(html)
            value = json.loads(html[slice(*spans[REGISTRY[a.dataset]["inlineKey"]])])
            new = stamp_dataset(html, a.dataset, value, retrieved_at=a.retrieved, source_modified=a.source_modified)
        if new != html:
            write_text(path, new)
        print("OK: metadata for %d dataset(s) in %s" % (len(read_meta(new)["datasets"]), path))
        return
    spans = inline_spans(html)
    if META_KEY not in spans:
        sys.exit("No meta.json in the page. Run: python metadata.py init")
    meta = json.loads(html[slice(*spans[META_KEY])])
    if a.command == "show":
        for did, e in sorted(meta["datasets"].items()):
            print("%-13s v%-12s retrieved %-21s updated %-21s source-modified %-10s records %s" % (
                did, e["version"], e["retrievedAt"] or "unknown", e["lastUpdated"] or "unknown",
                e.get("sourceModified", "unknown"), e.get("recordCount", "-")))
        return
    data = {k: json.loads(html[s:e]) for k, (s, e) in spans.items() if k != META_KEY}
    errs = problems(meta, data)
    for did in stale(meta, data):
        print("note: %s changed since it was stamped; run: python metadata.py stamp %s" % (did, did))
    if errs:
        sys.exit("FAIL:\n  " + "\n  ".join(errs))
    print("OK: %d dataset(s)" % len(meta["datasets"]))


if __name__ == "__main__":
    main()
