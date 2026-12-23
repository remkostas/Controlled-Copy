"""FR-STU-09: delete a single Studio output (issue #71)."""

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.stage1]

TEXT = "Inbound trucks are unloaded at dock two. The shift lead confirms every recount."


def outputs(db) -> list[str]:
    return [row["id"] for row in db.execute("SELECT id FROM studio_output ORDER BY rowid")]


def delete(visitor, output_id, notebook_id=None):
    url = f"/notebooks/{notebook_id or visitor.notebook_id}/outputs/{output_id}"
    return visitor.client.delete(url, headers=visitor.json_headers())


def test_tc_stu_009_only_the_chosen_output_goes(visitor, db):
    visitor.paste("Dock rules", TEXT)
    visitor.ask("Where are trucks unloaded?")
    first, second = (visitor.briefing().json()["output_id"] for _ in range(2))
    assert delete(visitor, first).status_code == 200
    assert outputs(db) == [second]
    for table, count in (("source", 1), ("chat_message", 2)):
        sql = f"SELECT COUNT(*) FROM {table} WHERE notebook_id = ?"
        assert db.execute(sql, (visitor.notebook_id,)).fetchone()[0] == count
    page = visitor.refresh().page
    assert f"output-{second}" in page and f"output-{first}" not in page
    assert delete(visitor, first).status_code == 404, "already gone"


def test_tc_stu_009_the_placeholder_of_a_removed_output_can_go(visitor, db):
    visitor.paste("Dock rules", TEXT)
    output_id = visitor.briefing().json()["output_id"]
    visitor.client.delete(f"/sources/{visitor.sources[0]}", headers=visitor.json_headers())
    assert outputs(db) == [output_id], "a deleted source leaves a placeholder"
    assert f'hx-delete="/notebooks/{visitor.notebook_id}/outputs/{output_id}"' in visitor.refresh().page
    assert delete(visitor, output_id).status_code == 200
    assert outputs(db) == []


def test_tc_stu_009_another_visitor_cannot_delete_it(visitor, make_visitor, db):
    visitor.paste("Dock rules", TEXT)
    output_id = visitor.briefing().json()["output_id"]
    other = make_visitor()
    assert delete(other, output_id, visitor.notebook_id).status_code == 404
    assert delete(other, output_id).status_code == 404, "nor through a notebook of their own"
    assert outputs(db) == [output_id]
