"""FR-SRC-12: filter the source list by name and file type (stage 1, one part of issue #41)."""

import threading
import unicodedata

import pytest

from tests.e2e.conftest import confirm
from tests.e2e.test_core_functions import GUIDE, SOP, add
from tests.e2e.test_journey_a import CONTRAST_JS, ask, login
from tests.helpers.second_source import handbook

pytestmark = [pytest.mark.e2e, pytest.mark.stage1]

SOP_TITLE = "Inbound Receiving Procedure"
GUIDE_TITLE = "Goods Receipt Error Guide"
# As a Mac stores the name: "u" followed by a combining diaeresis.
CHECK = (unicodedata.normalize("NFD", "Prüfung Receiving.txt"), b"Every pallet is checked twice.")
ALL = [SOP_TITLE, GUIDE_TITLE, "handbook", "Prüfung Receiving"]


def titles(page) -> list[str]:
    shown = page.locator(".source:visible .source__title span").all_inner_texts()
    return [unicodedata.normalize("NFC", title) for title in shown]


def status(page) -> str:
    return page.locator("#filter-status").inner_text()


def select_all(page) -> str:
    return " ".join(page.locator(".select-all").inner_text().split())


def four_sources(page, server_url, width: int = 1366) -> None:
    page.set_viewport_size({"width": width, "height": 844 if width < 900 else 768})
    login(page, server_url)
    if width < 900:
        page.click(".mobile-tabs [data-tab='sources']")
    for count, file in enumerate([SOP, GUIDE, ("handbook.pdf", handbook()), CHECK], start=1):
        add(page, file, count)
    assert titles(page) == ALL


@pytest.mark.parametrize("width", [1366, 390, 320])
def test_tc_src_014_by_name_by_type_and_by_both(page, server_url, width):
    four_sources(page, server_url, width)
    name = page.get_by_role("searchbox", name="Filter by name")
    kind = page.get_by_role("combobox", name="Filter by file type")
    clear = page.get_by_role("button", name="Clear filter")
    assert kind.locator("option").all_inner_texts() == ["All types", "Markdown", "PDF", "Text"]
    assert not clear.is_visible()

    name.fill("RECEIVING")
    assert titles(page) == [SOP_TITLE, "Prüfung Receiving"], "capitals do not matter"
    assert status(page).startswith("2 of 4 shown")
    kind.select_option("Text")
    assert titles(page) == ["Prüfung Receiving"], "both together"
    name.fill("")
    kind.select_option("PDF")
    assert titles(page) == ["handbook"], "by type alone"
    kind.select_option("")
    for typed in ("prufung", "Prüfung", "  receiving  prüf "):
        name.fill(typed)
        assert titles(page) == ["Prüfung Receiving"], typed
    name.fill("   ")
    assert titles(page) == ALL and not clear.is_visible(), "spaces are no filter"

    name.fill("no such source")
    kind.select_option("Markdown")
    assert titles(page) == [] and status(page).startswith("No matches")
    assert not page.locator(".select-all").is_visible()
    panel = page.locator("#sources-panel .panel__body").bounding_box()
    for control in (name, kind, page.locator("#filter-status"), clear):
        box = control.bounding_box()
        assert box["x"] >= panel["x"] and box["x"] + box["width"] <= panel["x"] + panel["width"]
    assert page.evaluate(CONTRAST_JS) == []
    clear.click()
    assert titles(page) == ALL
    # On a phone the text field would open the keyboard over the list.
    focused = "filter-name" if width > 900 else "filter-type"
    assert page.evaluate("document.activeElement.id") == focused
    assert name.input_value() == "" and kind.input_value() == ""
    assert select_all(page) == "Select all sources (4/4)"
    assert page.js_errors == []


def test_tc_src_014_with_the_keyboard_and_a_screen_reader(page, server_url):
    four_sources(page, server_url)
    page.click(".studio-action:has-text('Briefing')")
    page.locator("#output-reader").wait_for()
    assert page.get_by_role("group", name="Filter sources").is_visible()
    page.focus("#filter-name")
    page.keyboard.type("guide")
    assert titles(page) == [GUIDE_TITLE]
    assert page.get_by_role("status").filter(has_text="1 of 4 shown").count() == 1
    page.keyboard.press("Escape")
    assert titles(page) == ALL and page.input_value("#filter-name") == ""
    assert page.locator("#output-reader").is_visible(), "Escape does one thing at a time"
    # Nothing is left to show, but the change is still announced.
    assert page.locator("#filter-status").text_content() == "All 4 sources shown"
    assert "visually-hidden" in page.locator("#filter-status").get_attribute("class")
    page.keyboard.press("Tab")
    page.keyboard.type("PDF")  # a closed menu chooses by typing
    assert titles(page) == ["handbook"]
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    assert titles(page) == ALL
    assert page.evaluate("document.activeElement.id") == "filter-name", "the focus is not lost"
    page.keyboard.press("Escape")
    assert not page.locator("#output-reader").is_visible(), "an empty field leaves Escape alone"
    assert page.js_errors == []


def test_tc_src_014_a_hidden_source_keeps_its_selection(page, server_url):
    four_sources(page, server_url)
    page.fill("#filter-name", "guide")
    assert status(page) == "1 of 4 shown, 3 hidden still selected"
    turn = ask(page, "What is the forklift speed limit in the yard?")
    assert "Searched 4 selected sources for" in turn.inner_text(), "the filter changes no answer"
    # Select all acts on what is shown, and says so.
    row = page.locator(".select-all")
    assert select_all(page) == "Select all shown sources (1/1)"
    row.locator("input").uncheck()
    assert page.locator("input[name=source_ids]:checked").count() == 3
    page.click("[data-clear-filter]")
    assert select_all(page) == "Select all sources (3/4)"
    assert row.locator("input").evaluate("el => el.indeterminate")
    row.locator("input").check()
    row.locator("input").uncheck()
    page.select_option("#filter-type", "PDF")
    assert status(page) == "1 of 4 shown"
    row.locator("input").check()
    turn = ask(page, "What is the forklift speed limit in the yard?")
    assert "Searched 1 selected source for" in turn.inner_text()
    assert page.js_errors == []


def test_tc_src_014_the_filter_stays_when_a_source_is_added(page, server_url):
    login(page, server_url)
    assert not page.locator("#source-filter").is_visible()
    add(page, SOP, 1)
    assert not page.locator("#source-filter").is_visible(), "one source needs no filter"
    add(page, GUIDE, 2)
    page.select_option("#filter-type", "Markdown")
    page.fill("#filter-name", "note")
    add(page, ("Note one.md", b"# Note one\n\nDock 3 is closed."), 3)
    assert titles(page) == ["Note one"], "a source that matches is shown"
    assert status(page) == "1 of 3 shown, 2 hidden still selected"
    add(page, ("handbook.pdf", handbook()), 4)
    assert titles(page) == ["Note one"], "a source that does not match is hidden"
    assert status(page) == "The added source does not match. 1 of 4 shown, 3 hidden still selected"
    assert page.input_value("#filter-name") == "note"
    assert page.input_value("#filter-type") == "Markdown"
    assert "PDF" in page.locator("#filter-type option").all_inner_texts()
    page.fill("#filter-name", "")
    assert status(page) == "3 of 4 shown, 1 hidden still selected", "said once"
    page.click("[data-clear-filter]")
    assert len(titles(page)) == 4
    assert page.js_errors == []


def test_tc_src_014_kept_while_working_and_gone_on_the_next_visit(page, server_url):
    four_sources(page, server_url)

    def delete_first_shown() -> None:
        page.locator(".source:visible .source__delete").first.click()
        with page.expect_navigation():
            confirm(page, "Delete")

    page.select_option("#filter-type", "Markdown")
    page.locator(".source:visible .source__title").first.click()
    page.click("[data-close-viewer]")
    assert titles(page) == [SOP_TITLE, GUIDE_TITLE], "kept after reading a source"
    delete_first_shown()
    assert titles(page) == [GUIDE_TITLE] and page.input_value("#filter-type") == "Markdown"
    delete_first_shown()
    assert titles(page) == ["handbook", "Prüfung Receiving"], "nothing left to match: the full list"
    assert page.input_value("#filter-type") == ""
    add(page, SOP, 3)
    page.fill("#filter-name", "handbook")
    delete_first_shown()
    assert titles(page) == ["Prüfung Receiving", SOP_TITLE], "the same for a name"
    page.fill("#filter-name", "inbound")
    page.reload()
    assert titles(page) == ["Prüfung Receiving", SOP_TITLE] and page.input_value("#filter-name") == ""
    assert page.evaluate("() => sessionStorage.getItem('cc-source-filter')") is None
    assert page.js_errors == []


def test_tc_src_014_a_delete_keeps_hidden_sources_deselected(page, server_url):
    """Review of the filter: the page reloads after a delete and selected every source again, now
    also the ones the filter hides."""
    four_sources(page, server_url)
    page.locator(".select-all input").uncheck()
    page.fill("#filter-name", "receiving")
    page.locator(".select-all input").check()
    page.locator(".source:visible .source__delete").first.click()
    with page.expect_navigation():
        confirm(page, "Delete")
    assert titles(page) == ["Prüfung Receiving"]
    assert status(page) == "1 of 3 shown"
    turn = ask(page, "What is the forklift speed limit in the yard?")
    assert "Searched 1 selected source for" in turn.inner_text()
    page.click("[data-clear-filter]")
    assert select_all(page) == "Select all sources (1/3)"
    assert page.js_errors == []


def test_tc_src_014_typing_while_an_upload_runs(page, server_url, fake):
    """Review of the filter: an upload that finished in the middle of a word emptied the field."""
    four_sources(page, server_url)
    typed, embed = threading.Event(), fake.embed

    def slow(*args, **kwargs):
        typed.wait(10)
        return embed(*args, **kwargs)

    fake.embed = slow
    file = {"name": "Zebra.txt", "mimeType": "text/plain", "buffer": b"Dock 3 is closed."}
    page.set_input_files("input[type=file]", file)
    page.fill("#filter-name", "guide")
    typed.set()
    page.wait_for_function("() => document.querySelectorAll('.source').length === 5")
    assert page.input_value("#filter-name") == "guide" and titles(page) == [GUIDE_TITLE]
    assert status(page) == "The added source does not match. 1 of 5 shown, 4 hidden still selected"
    assert page.js_errors == []


def test_tc_src_014_names_as_people_type_them(page, server_url):
    login(page, server_url)
    for count, name in enumerate(["Driver's list", "Hauptstraße (C++)", "Other"], start=1):
        add(page, (f"{name}.txt", b"Dock 3 is closed."), count)
    listed = titles(page)
    for typed, position in [("driver’s", 0), ("STRASSE", 1), ("(c++", 1)]:
        page.fill("#filter-name", typed)
        assert titles(page) == [listed[position]], typed
    assert page.js_errors == []


def test_tc_src_014_no_filter_over_a_missing_list(page, server_url):
    """Review of the filter: an error without a place of its own replaces the list, and the status
    line kept counting sources that were no longer there."""
    login(page, server_url)
    add(page, SOP, 1)
    add(page, GUIDE, 2)
    page.fill("#filter-name", "guide")
    file = {"name": "big.txt", "mimeType": "text/plain", "buffer": b"pallet " * 1_800_000}
    page.set_input_files("input[type=file]", file)
    page.locator("#source-list-wrap", has_text="too large").wait_for()
    assert not page.locator("#source-filter").is_visible()
