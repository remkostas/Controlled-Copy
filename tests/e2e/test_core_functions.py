"""The core promises in a real browser, one test each (issue #66)."""

import pytest

from tests.conftest import CORPUS
from tests.e2e.conftest import confirm
from tests.e2e.test_journey_a import ask, login
from tests.helpers.second_source import QUESTION, archive, handbook, script_the_model

pytestmark = [pytest.mark.e2e, pytest.mark.stage1]

SOP = CORPUS / "SOP-INB-001_inbound-receiving_rev3.md"
GUIDE = CORPUS / "GUIDE-WMS-003_goods-receipt-errors_rev1.md"
# Answered from the guide when it may be used, and from the receiving procedure otherwise.
CODE_QUESTION = "Where do I look up the error code shown by the WMS?"


def add(page, file, count: int) -> None:
    """Upload a path, or a name and bytes, and wait until the list holds `count` sources."""
    payload = (
        {"name": file[0], "mimeType": "application/octet-stream", "buffer": file[1]}
        if isinstance(file, tuple)
        else str(file)
    )
    page.set_input_files("input[type=file]", payload)
    page.wait_for_function("n => document.querySelectorAll('.source').length === n", arg=count)


def source(page, text: str):
    return page.locator(".source", has_text=text)


def cited_labels(turn) -> list[str]:
    return [chip.get_attribute("title") or "" for chip in turn.locator("button.cite").all()]


def test_tc_ui_014_an_uncovered_question_is_refused(page, server_url, fake):
    login(page, server_url)
    add(page, SOP, 1)
    turn = ask(page, "What is the forklift speed limit in the yard?")
    assert "Not in the selected sources" in turn.locator(".refusal").inner_text()
    assert "Searched 1 selected source for" in turn.inner_text()
    assert turn.locator(".answer").count() == 0 and turn.locator("button.cite").count() == 0
    assert [c for c in fake.chat_calls if c.schema_name == "answer"] == [], "no model wrote an answer"
    assert page.js_errors == []


def test_tc_ui_015_a_deselected_source_is_not_used(page, server_url):
    login(page, server_url)
    add(page, SOP, 1)
    add(page, GUIDE, 2)
    assert any("GUIDE-WMS-003" in label for label in cited_labels(ask(page, CODE_QUESTION)))
    source(page, "Goods Receipt Error Guide").locator("input[name=source_ids]").uncheck()
    turn = ask(page, CODE_QUESTION)
    labels = cited_labels(turn)
    assert labels and all("SOP-INB-001" in label for label in labels), labels
    assert "from 1 source" in turn.locator(".answer__foot").inner_text()
    assert page.js_errors == []


def test_tc_ui_016_a_deleted_source_is_gone_from_the_list_and_from_new_answers(page, server_url):
    login(page, server_url)
    add(page, SOP, 1)
    add(page, GUIDE, 2)
    assert any("GUIDE-WMS-003" in label for label in cited_labels(ask(page, CODE_QUESTION)))
    source(page, "Goods Receipt Error Guide").locator(".source__delete").click()
    confirm(page, "Delete")
    page.wait_for_function("() => document.querySelectorAll('.source').length === 1")
    assert source(page, "Goods Receipt Error Guide").count() == 0
    assert page.locator("#source-count").inner_text().startswith("1/")
    turn = ask(page, CODE_QUESTION)
    labels = cited_labels(turn)
    assert labels and all("SOP-INB-001" in label for label in labels), labels
    page.reload()
    assert page.locator(".source").count() == 1, "still gone after a reload"
    assert page.js_errors == []


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        ("photo.png", b"\x89PNG\r\n\x1a\n" + b"\0" * 64, "Unsupported file type"),
        ("fake.pdf", b"This is not a PDF.", "not a valid PDF"),
        ("big.txt", b"pallet " * 200_000, "larger than 1 MB"),
    ],
    ids=["unsupported", "not-a-pdf", "too-large"],
)
def test_tc_ui_017_a_rejected_upload_says_why_and_changes_nothing(
    page, settings, server_url, name, data, message
):
    settings.max_file_bytes = 1024 * 1024
    login(page, server_url)
    add(page, SOP, 1)
    page.set_input_files(
        "input[type=file]", {"name": name, "mimeType": "application/octet-stream", "buffer": data}
    )
    page.locator("#add-source-status", has_text=message).wait_for()
    assert page.locator(".source").count() == 1
    page.reload()
    assert page.locator(".source").count() == 1, "nothing was stored"
    assert ask(page, "What is the purpose of the procedure?").locator("button.cite").count() >= 1


def test_tc_ui_018_a_second_source_keeps_the_answer(page, server_url, fake, monkeypatch):
    script_the_model(fake, monkeypatch)
    login(page, server_url)
    add(page, ("handbook.pdf", handbook()), 1)
    assert ask(page, QUESTION).locator("button.cite").count() == 1
    add(page, ("archive.pdf", archive()), 2)
    page.click("#new-chat")
    with page.expect_navigation():
        confirm(page, "Start a new chat")
    turn = ask(page, QUESTION)
    assert turn.locator(".refusal").count() == 0
    assert any("handbook" in label for label in cited_labels(turn))
    assert page.js_errors == []
