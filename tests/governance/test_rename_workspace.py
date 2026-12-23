"""FR-NB-04: the curated workspace keeps its name (issue #70)."""

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.stage2]


def test_tc_nb_004_the_curated_workspace_keeps_its_name(workspace):
    visitor = workspace.visitor
    response = visitor.client.post(
        f"/notebooks/{workspace.id}/title", data={"title": "Mine"}, headers=visitor.json_headers()
    )
    assert response.status_code == 409
    workspace.refresh()
    assert "<h1>Inbound Operations</h1>" in workspace.page
    assert "rename-notebook" not in workspace.page, "the page does not offer it"
