"""FR-NB-04: rename a personal notebook (issue #70)."""

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.stage1]


def rename(visitor, title, notebook_id=None):
    return visitor.client.post(
        f"/notebooks/{notebook_id or visitor.notebook_id}/title",
        data={"title": title},
        headers=visitor.json_headers(),
    )


def test_tc_nb_004_a_new_name_shows_in_the_menu_and_the_heading(visitor):
    assert rename(visitor, "  Dock   rules ").json()["title"] == "Dock rules"
    page = visitor.refresh().page
    assert "<h1>Dock rules</h1>" in page and "selected>Dock rules</option>" in page
    assert "Untitled notebook" not in page


@pytest.mark.parametrize("title", ["", "   ", "x" * 61])
def test_tc_nb_004_an_unusable_name_changes_nothing(visitor, title):
    assert rename(visitor, title).status_code == 422
    assert "<h1>Untitled notebook</h1>" in visitor.refresh().page


def test_tc_nb_004_another_visitors_notebook_is_not_found(visitor, make_visitor):
    assert rename(make_visitor(), "Mine now", visitor.notebook_id).status_code == 404
    assert "<h1>Untitled notebook</h1>" in visitor.refresh().page


def test_tc_nb_004_the_name_is_shown_as_text(visitor):
    rename(visitor, "<b>Dock</b>")
    page = visitor.refresh().page
    assert "&lt;b&gt;Dock&lt;/b&gt;" in page and "<b>Dock</b>" not in page
