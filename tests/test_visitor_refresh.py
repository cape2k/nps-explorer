"""add_visitor_info.py: shared-code units, URL cleaning, retries and the partial-response guard."""
import io
import json
import urllib.error

import pytest

import add_visitor_info as av


@pytest.mark.parametrize("url", ["https://www.nps.gov/abli/index.htm", "http://amache.org", "https://x.org:8080/a?b=1"])
def test_clean_url_keeps_good_addresses(url):
    assert av.clean_url(url) == url


@pytest.mark.parametrize("url", ["https://www.nps.govThe park grounds will be closed.", "javascript:alert(1)", "nps.gov", None])
def test_clean_url_drops_bad_ones(url):
    assert av.clean_url(url) == ""


def snap(units, alerts):
    return {"parks": {str(i): {"a": [{}] * alerts} for i in range(units)}}


def test_shrunk():
    assert av.shrunk(None, snap(1, 0)) == []
    assert av.shrunk(snap(100, 2), snap(95, 2)) == []
    assert len(av.shrunk(snap(100, 2), snap(50, 0))) == 2


def test_get_json_retries_server_errors(monkeypatch):
    calls = []

    def fake(req, timeout):
        calls.append(1)
        if len(calls) < 3:
            raise urllib.error.HTTPError("u", 503, "busy", {}, None)
        return io.BytesIO(json.dumps({"data": []}).encode())

    monkeypatch.setattr(av.urllib.request, "urlopen", fake)
    monkeypatch.setattr(av.time, "sleep", lambda s: None)
    assert av.get_json("req") == {"data": []}
    assert len(calls) == 3


def test_get_json_does_not_retry_a_bad_key(monkeypatch):
    calls = []

    def fake(req, timeout):
        calls.append(1)
        raise urllib.error.HTTPError("u", 403, "no", {}, None)

    monkeypatch.setattr(av.urllib.request, "urlopen", fake)
    with pytest.raises(urllib.error.HTTPError):
        av.get_json("req")
    assert len(calls) == 1


def test_historical_parks_are_in_the_historic_group():
    with open("data/parks.json", encoding="utf-8") as f:
        parks = json.load(f)["parks"]
    wrong = [p[0] for p in parks if p[1].endswith("National Historical Park") and p[5] != 2]
    assert wrong == []
