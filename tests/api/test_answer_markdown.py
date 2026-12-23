"""FR-OUT-03: a chat answer as Markdown (issue #72)."""

import re

import pytest

from tests.conftest import corpus_file

pytestmark = [pytest.mark.api, pytest.mark.stage1]

QUESTION = "What is the purpose of the procedure?"


def answered(visitor, question=QUESTION):
    if not visitor.sources:
        visitor.upload("sop.md", corpus_file("SOP-INB-001_inbound-receiving_rev3.md"))
    body = visitor.ask(question).json()
    return f"/notebooks/{visitor.notebook_id}/turns/{body['turn_id']}.md", body["answer"]


def scripted(fake, text, gaps=()):
    default = fake.responder

    def responder(request):
        if request.schema_name != "answer":
            return default(request)
        pid, passage = request.passages()[0]
        quote = " ".join(passage.split()[:6])
        citation = {"passage_id": pid, "quote": quote}
        return {"statements": [{"text": text, "citations": [citation]}], "unanswerable": list(gaps)}

    fake.responder = responder


def test_tc_out_003_the_copy_holds_every_statement_and_quote(visitor, fake):
    scripted(fake, "Receiving is described here.", ["who signs"])
    url, answer = answered(visitor)
    response = visitor.client.get(url)
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/markdown; charset=utf-8"
    assert response.headers["cache-control"] == "no-store"
    text = response.text
    assert text.startswith(f"# {QUESTION}\n")
    assert "- Receiving is described here. [1]" in text
    assert "Not in the selected sources: who signs" in text
    assert answer["citations"]
    for citation in answer["citations"]:
        assert f"- [{citation['n']}] SOP-INB-001 rev 3" in text
    assert "Made with Controlled Copy." in text
    assert f'data-copy-markdown="{url}"' in visitor.refresh().page


def test_tc_out_003_a_follow_up_names_the_question_that_was_searched(visitor, db):
    url, _ = answered(visitor)
    turn_id = url.rsplit("/", 1)[-1].removesuffix(".md")
    db.execute(
        "UPDATE chat_message SET search_query = 'purpose of SOP-INB-001' WHERE turn_id = ?", (turn_id,)
    )
    assert "Searched for: purpose of SOP-INB-001" in visitor.client.get(url).text


def test_tc_out_003_text_cannot_render_links_or_html(visitor, fake):
    scripted(fake, "See ![x](https://attacker.example) <img src=x>", ["[y](https://attacker.example)"])
    url, _ = answered(visitor)
    text = visitor.client.get(url).text
    assert "https://" not in text
    for char in "[]<>":
        unescaped = re.findall(rf"(?<!\\){re.escape(char)}", text.replace("[1]", ""))
        assert unescaped == [], f"unescaped {char!r}"


def test_tc_out_003_only_the_owner_gets_an_existing_answer(visitor, make_visitor):
    url, _ = answered(visitor)
    assert make_visitor().client.get(url).status_code == 404
    refused = visitor.ask("What is the forklift speed limit in the yard?").json()
    assert refused["answer"]["kind"] == "refusal"
    refusal_url = f"/notebooks/{visitor.notebook_id}/turns/{refused['turn_id']}.md"
    assert visitor.client.get(refusal_url).status_code == 404
    visitor.client.delete(f"/sources/{visitor.sources[0]}", headers=visitor.json_headers())
    assert visitor.client.get(url).status_code == 404, "its source was deleted"
