"""FR-UI-19: the Resolution Card form starts with the visitor's own situation (issue #54)."""

from tests.e2e.test_journey_b import login, pytestmark, settings  # noqa: F401


def test_tc_ui_019_own_situation_first_and_examples_below(page, server_url):
    login(page, server_url)
    page.select_option("#nb-select", label="Inbound Operations")
    page.wait_for_selector("h1:has-text('Inbound Operations')")
    order = page.locator(".card-form textarea, .card-form select").evaluate_all("els => els.map(e => e.id)")
    assert order[:2] == ["situation", "scenario"]

    page.select_option("#scenario", label="Short delivery")
    example = page.input_value("#situation")
    assert example, "an example fills the situation"
    page.locator("#situation").press_sequentially(" Two units are damaged.")
    assert page.input_value("#situation") == example + " Two units are damaged."
    assert page.input_value("#scenario") == "", "the text is no longer that example"
    page.select_option("#scenario", label="Short delivery")
    assert page.input_value("#situation") == example, "the same example can be chosen again"
    assert page.js_errors == []
