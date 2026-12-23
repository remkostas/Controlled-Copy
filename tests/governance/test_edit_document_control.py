"""FR-META-03: edit a source's document control after upload (issue #53)."""

import json

import pytest
from fastapi.testclient import TestClient

from controlled_copy.app import create_app
from tests.conftest import Visitor
from tests.governance.test_metadata_form import FORM, paste
from tests.helpers.cards import card_responder, empty_card, passage_with

pytestmark = [pytest.mark.integration, pytest.mark.stage3]

DRAFT = {**FORM, "doc_status": "draft"}


def edit(visitor, source_id, form):
    return visitor.client.post(
        f"/sources/{source_id}/document-control", data=form, headers=visitor.json_headers()
    )


def stored(db, source_id):
    row = db.execute("SELECT * FROM source WHERE id = ?", (source_id,)).fetchone()
    return json.loads(row["metadata_json"] or "null"), row["metadata_origin"]


def photograph(request):
    pid, quote = passage_with(request, "Every damaged pallet is photographed before unloading")
    citation = {"passage_id": pid, "quote": quote}
    return empty_card(
        required_actions=[{"type": "requirement", "text": "Photograph it.", "citations": [citation]}]
    )


def build_card(visitor, source_ids):
    response = visitor.client.post(
        f"/notebooks/{visitor.notebook_id}/studio/resolution-card",
        data={
            "situation": "A damaged pallet arrived at the dock.",
            "site": "HAM-01",
            "source_ids": source_ids,
        },
        headers=visitor.json_headers(),
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_tc_meta_003_approving_a_draft_changes_new_cards_and_marks_the_old_one(visitor, fake, db):
    fake.responder = card_responder(photograph)
    source_id = paste(visitor, DRAFT).json()["source_id"]
    old = build_card(visitor, [source_id])
    assert old["output"]["card"]["status"] != "supported"

    embedded = fake.embed_calls
    assert edit(visitor, source_id, FORM).json()["outdated"] == 1
    assert fake.embed_calls == embedded, "nothing is indexed again"
    new = build_card(visitor, [source_id])
    assert new["output"]["card"]["status"] == "supported" and "outdated" not in new["output"]

    base = f"/notebooks/{visitor.notebook_id}/outputs/"
    for output_id, outdated in ((old["output_id"], True), (new["output_id"], False)):
        markdown = visitor.client.get(f"{base}{output_id}.md").text
        printed = visitor.client.get(f"{base}{output_id}/print").text
        assert ("> **Outdated.**" in markdown) is outdated
        assert ("<strong>Outdated.</strong>" in printed) is outdated
    page = visitor.refresh().page
    assert (
        page.count("<strong>Outdated.</strong>") == 1 and page.count('output__meta">Outdated · 1 source') == 1
    )


def test_tc_meta_003_a_card_that_did_not_use_the_source_is_marked_too(visitor, fake, db):
    """A newer revision supersedes an older one even when it is not selected."""
    fake.responder = card_responder(photograph)
    used = paste(visitor, FORM).json()["source_id"]
    newer = paste(visitor, {**DRAFT, "doc_revision": "3"}).json()["source_id"]
    build_card(visitor, [used])
    assert edit(visitor, newer, {**FORM, "doc_revision": "3"}).json()["outdated"] == 1


def test_tc_meta_003_an_edit_while_a_card_is_built_marks_that_card(visitor, fake, db):
    source_id = paste(visitor, FORM).json()["source_id"]

    def edited_meanwhile(request):
        db.execute(
            "UPDATE source SET metadata_json = json_set(metadata_json, '$.status', 'obsolete') WHERE id = ?",
            (source_id,),
        )
        return photograph(request)

    fake.responder = card_responder(edited_meanwhile)
    card = build_card(visitor, [source_id])
    assert "outdated" in card["output"]
    assert "<strong>Outdated.</strong>" in visitor.refresh().page


def test_tc_meta_003_saving_without_a_change_marks_nothing(visitor, fake):
    fake.responder = card_responder(photograph)
    source_id = paste(visitor, FORM).json()["source_id"]
    build_card(visitor, [source_id])
    assert edit(visitor, source_id, FORM).json()["outdated"] == 0
    assert "<strong>Outdated.</strong>" not in visitor.refresh().page


def test_tc_meta_003_front_matter_outside_the_form_is_kept_and_clearing_removes_all(visitor, db):
    data = (
        b"---\ndocument_id: FILE-1\nstatus: draft\nowner_role: QA lead\n---\n# Note\n\nCount every pallet.\n"
    )
    source_id = visitor.upload("note.md", data).json()["source_id"]
    assert edit(visitor, source_id, FORM).status_code == 200
    metadata, origin = stored(db, source_id)
    assert metadata["document_id"] == "DOCK-RULE-1" and metadata["owner_role"] == "QA lead"
    assert origin == "asserted"
    assert edit(visitor, source_id, dict.fromkeys(FORM, "")).status_code == 200
    assert stored(db, source_id) == (None, "none")


@pytest.mark.parametrize("change", [{"doc_status": "released"}, {"doc_effective_from": "soon"}])
def test_tc_meta_003_an_unusable_form_changes_nothing(visitor, db, change):
    source_id = paste(visitor, FORM).json()["source_id"]
    before = stored(db, source_id)
    assert edit(visitor, source_id, {**FORM, **change}).status_code == 422
    assert stored(db, source_id) == before


def test_tc_meta_003_only_the_owner_edits(visitor, make_visitor, db):
    source_id = paste(visitor, DRAFT).json()["source_id"]
    before = stored(db, source_id)
    other = make_visitor()
    assert edit(other, source_id, FORM).status_code == 404
    assert other.client.get(f"/sources/{source_id}/document-control").status_code == 404
    no_token = visitor.client.post(f"/sources/{source_id}/document-control", data=FORM)
    assert no_token.status_code == 403
    assert stored(db, source_id) == before


def test_tc_meta_003_curated_documents_cannot_be_edited(workspace, db):
    source_id = workspace.source_ids[0]
    before = stored(db, source_id)
    assert edit(workspace.visitor, source_id, FORM).status_code == 409
    assert workspace.visitor.client.get(f"/sources/{source_id}/document-control").status_code == 409
    assert stored(db, source_id) == before
    assert "/document-control" not in workspace.page, "the page does not offer it"


def test_tc_meta_003_no_control_without_the_layer(settings, fake):
    app = create_app(settings.model_copy(update={"feature_governance": False}), fake, run_purge=False)
    with TestClient(app) as client:
        visitor = Visitor(client).login()
        source_id = visitor.paste("Dock rule", "Count every pallet.").json()["source_id"]
        assert "document-control" not in visitor.refresh().page
        assert client.get(f"/sources/{source_id}/document-control").status_code == 404
