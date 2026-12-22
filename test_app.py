"""Browser tests for the main paths.

    pip install -r requirements-test.txt
    playwright install chromium
    pytest tests

Map tiles and fonts are blocked so results don't depend on those hosts; MapLibre itself loads from cdnjs.
Set MAPLIBRE_JS to a local maplibre-gl.js to run fully offline.
"""
import functools
import http.server
import os
import re
import threading
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


# The park data is fetched from data/parks.json, which a file:// page cannot do, so the page is served from here.
SERVER = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
threading.Thread(target=SERVER.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d/" % SERVER.server_port
PAGE = BASE + "index.html"
DESKTOP = {"width": 1200, "height": 850}
PHONE = {"width": 390, "height": 844}
expect.set_options(timeout=20_000)


def route(r):
    url, local = r.request.url, os.environ.get("MAPLIBRE_JS")
    if url.startswith(BASE):
        return r.continue_()
    if url.endswith("maplibre-gl.min.js"):
        return r.fulfill(path=local, content_type="text/javascript") if local else r.continue_()
    return r.abort()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        yield b
        b.close()


@pytest.fixture
def open_app(browser):
    """open_app(suffix, viewport) loads the page, waits for the map, and fails the test on any script error."""
    contexts, errors = [], []

    def go(suffix="", viewport=DESKTOP):
        context = browser.new_context(viewport=viewport, reduced_motion="reduce")
        contexts.append(context)
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route(re.compile(r"^https?:"), route)
        page.goto(PAGE + suffix)
        # the app adds map= to the address once the map is ready
        page.wait_for_function("location.search.includes('map=')", timeout=60_000)
        return page

    yield go
    for c in contexts:
        c.close()
    assert not errors, errors


@pytest.mark.parametrize("query, name", [
    ("yosmite", "Yosemite National Park"),
    ("haleakala", "Haleakal\u0101 National Park"),
    ("mt rainier", "Mount Rainier National Park"),
])
def test_search(open_app, query, name):
    page = open_app()
    page.fill("#q", query)
    expect(page.locator("#ac li").first).to_contain_text(name)
    page.press("#q", "Enter")
    expect(page.locator("#card h2")).to_have_text(name)


def test_filters_are_shareable_and_clear(open_app):
    page = open_app()
    page.click('[data-g="2"]')
    page.select_option("#st", "Virginia")
    expect(page).to_have_url(re.compile(r"type=historic&state=Virginia"))
    expect(page.locator("#list")).to_contain_text("Maggie L. Walker")

    shared = open_app("?" + page.url.split("?", 1)[1])
    expect(shared.locator("#st")).to_have_value("Virginia")
    expect(shared.locator('[data-g="2"]')).to_have_attribute("aria-pressed", "true")

    shared.click("#clearFilters")
    expect(shared.locator("#st")).to_have_value("")
    expect(shared).not_to_have_url(re.compile("type=|state="))


def test_open_and_close_card(open_app):
    page = open_app()
    page.fill("#q", "yose")
    page.press("#q", "Enter")
    expect(page).to_have_url(re.compile("#yose$"))
    expect(page.locator("#card")).to_contain_text("Entrance fee")
    expect(page.locator("#card a.btn")).to_have_attribute("href", "https://www.nps.gov/yose/index.htm")
    hours = page.locator("#card details.sec", has_text="Hours and closures")
    expect(hours).not_to_have_attribute("open", "")
    hours.locator("summary").first.click()
    expect(hours).to_have_attribute("open", "")
    page.click("#back")
    expect(page.locator("#card")).to_be_hidden()
    expect(page).not_to_have_url(re.compile("#yose"))


def test_deep_link_and_trail_toggle(open_app):
    page = open_app("#cali")
    expect(page.locator("#card h2")).to_contain_text("California")
    toggle = page.locator("#trToggle")
    expect(toggle).to_have_attribute("aria-pressed", "true")
    toggle.click()
    expect(toggle).to_have_attribute("aria-pressed", "false")


def test_phone_layout(open_app):
    page = open_app(viewport=PHONE)
    expect(page.locator("#legend")).to_be_hidden()
    expect(page.locator("#vcTog")).to_be_visible()
    expect(page.locator("#sheet")).to_have_attribute("data-sheet", "mid")
    page.click("#handle")
    expect(page.locator("#sheet")).to_have_attribute("data-sheet", "max")
    page.fill("#q", "acadia")
    page.press("#q", "Enter")
    expect(page.locator("#card h2")).to_have_text("Acadia National Park")
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]


def test_closed_today_tag_and_filter(browser):
    html = Path(__file__).resolve().parent.parent.joinpath("index.html").read_text(encoding="utf-8")
    asof = re.search(r'"asof":\s*"(\d{4}-\d{2}-\d{2})"', html).group(1)
    context = browser.new_context(viewport=DESKTOP)
    page = context.new_page()
    page.clock.set_fixed_time(asof + "T18:00:00Z")
    page.route(re.compile(r"^https?:"), route)
    page.goto(PAGE)
    page.wait_for_function("location.search.includes('map=')", timeout=60_000)
    page.click("#openChip")
    expect(page).to_have_url(re.compile("open=1"))
    expect(page.locator("#list")).not_to_contain_text("Closed today")
    page.click("#clearFilters")
    expect(page.locator("#openChip")).to_have_attribute("aria-pressed", "false")
    context.close()


def test_copy_link(open_app):
    page = open_app("?sort=acres-desc#yose")
    page.evaluate("navigator.clipboard.writeText = t => { window.copied = t; return Promise.resolve() }")
    page.click("#copyLink")
    expect(page.locator("#copyLink")).to_have_text("Link copied")
    copied = page.evaluate("window.copied")
    assert copied.endswith("index.html#yose") and "?" not in copied


def test_directions_link(open_app):
    page = open_app("#yose")
    link = page.locator("#card a.dir")
    expect(link).to_have_attribute("href", re.compile(r"google\.com/maps/dir/\?api=1&destination=-?[\d.]+,-?[\d.]+$"))
    expect(open_app("#cali").locator("#card a.dir")).to_have_count(0)


def test_tab_title_follows_card(open_app):
    page = open_app("#yose")
    expect(page).to_have_title("Yosemite National Park | Find a park")
    page.click("#back")
    expect(page).to_have_title("Find a park")


def test_arrow_keys_move_between_list_rows(open_app):
    page = open_app()
    rows = page.locator("#list li button[data-c]")
    rows.first.focus()
    first = page.evaluate("document.activeElement.dataset.c")
    page.keyboard.press("ArrowDown")
    second = page.evaluate("document.activeElement.dataset.c")
    assert second != first
    page.keyboard.press("ArrowUp")
    expect(rows.first).to_be_focused()
    page.keyboard.press("End")
    expect(rows.last).to_be_focused()
    page.keyboard.press("Home")
    expect(rows.first).to_be_focused()


def test_slash_focuses_search(open_app):
    page = open_app()
    page.keyboard.press("/")
    expect(page.locator("#q")).to_be_focused()
    expect(page.locator("#q")).to_have_value("")
    page.keyboard.press("/")
    expect(page.locator("#q")).to_have_value("/")


def test_theme_button_sets_browser_bar_color(open_app):
    page = open_app()
    colors = "[...document.querySelectorAll('meta[name=theme-color]')].map(m => m.content)"
    page.click("#thm")
    assert page.evaluate(colors) == ["#3a2a1d", "#3a2a1d"]
    page.click("#thm")
    assert page.evaluate(colors) == ["#241a12", "#241a12"]
    page.click("#thm")
    assert page.evaluate(colors) == ["#3a2a1d", "#241a12"]


def test_trail_routes_setting_is_saved_in_url(open_app):
    page = open_app()
    page.uncheck("#trRoutes")
    expect(page).to_have_url(re.compile("routes=0"))
    page.reload()
    expect(page.locator("#trRoutes")).not_to_be_checked()
    page.check("#trRoutes")
    expect(page).not_to_have_url(re.compile("routes=0"))


def test_map_handles_units_with_and_without_boundaries(open_app):
    page = open_app()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    for code, name in (("yose", "Yosemite"), ("safe", "Santa Fe"), ("okci", "Oklahoma City")):
        page.evaluate("h => location.hash = h", code)
        expect(page.locator("#card")).to_contain_text(name)
    assert not errors


# ---- the park data file: failures are reported, not left as a blank page

@pytest.mark.parametrize("status, body, message", [
    (404, "not found", "could not be loaded (error 404)"),
    (200, "{not json", "could not be read"),
    (200, '{"parks": [], "vc": {}, "sb": {}}', "incomplete"),
])
def test_park_data_problems_show_a_message_and_retry(browser, status, body, message):
    page = browser.new_context(viewport=DESKTOP).new_page()
    page.route(re.compile(r"^https?:"), route)
    page.route("**/data/parks.json", lambda r: r.fulfill(status=status, body=body, content_type="application/json"))
    page.goto(PAGE)
    expect(page.locator("#loadMsg")).to_contain_text(message)
    expect(page.locator("#loadRetry")).to_be_visible()
    expect(page.locator("#list .empty")).to_contain_text("park list could not be loaded")


def test_park_data_request_failure_shows_a_message(browser):
    page = browser.new_context(viewport=DESKTOP).new_page()
    page.route(re.compile(r"^https?:"), route)
    page.route("**/data/parks.json", lambda r: r.abort())
    page.goto(PAGE)
    expect(page.locator("#loadMsg")).to_contain_text("could not be downloaded")
    expect(page.locator("#loadRetry")).to_be_visible()


def test_card_order_is_title_actions_summary(open_app):
    page = open_app("#yose")
    order = page.evaluate("[...document.querySelectorAll('#card > .head, #card > .cardacts, #card > .summary, #card > .desc')].map(e => e.classList[e.classList.length - 1])")
    assert order == ["head", "cardacts", "summary", "desc"]
    expect(page.locator("#card .where")).to_contain_text("California")
    assert page.evaluate("document.querySelector('#card').scrollWidth <= document.querySelector('#card').clientWidth")
