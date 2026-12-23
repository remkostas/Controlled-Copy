"""FR-IDX-03: requests to OpenRouter carry the privacy flags."""

import pytest

from controlled_copy.providers.openrouter import build_chat_request, build_embedding_request

pytestmark = [pytest.mark.unit, pytest.mark.stage1]


def test_tc_idx_003_embedding_request_uses_bge_m3_with_privacy_flags_and_batches():
    body = build_embedding_request(["one", "two", "three"], "baai/bge-m3")
    assert body["model"] == "baai/bge-m3"
    assert body["input"] == ["one", "two", "three"]
    assert body["extra_body"]["provider"]["zdr"] is True
    assert body["extra_body"]["provider"]["data_collection"] == "deny"


def test_tc_idx_003_embeddings_are_sent_in_batches(services, fake):
    from controlled_copy.ingestion.pipeline import embed_texts

    services.settings.embedding_batch_size = 2
    vectors = embed_texts(services, ["a b", "c d", "e f", "g h", "i j"])
    assert len(vectors) == 5
    assert fake.embed_calls == 3


def test_tc_idx_003_chat_request_requires_schema_support_and_privacy():
    messages = [{"role": "user", "content": "q"}]
    cap = {"prompt": 3.0, "completion": 15.0}
    body = build_chat_request(messages, {"type": "object"}, "answer", "m", cap)
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["strict"] is True
    assert body["extra_body"]["provider"] == {
        "zdr": True,
        "data_collection": "deny",
        "require_parameters": True,
        "max_price": {"prompt": 3.0, "completion": 15.0},
    }


def test_tc_idx_003_embedding_calls_retry_transient_errors(monkeypatch):
    import httpx2

    from controlled_copy.providers import openrouter

    monkeypatch.setattr(openrouter, "RETRY_BACKOFF", (0.0, 0.0))
    statuses = iter([429, 503, 200])

    def handler(request: httpx2.Request) -> httpx2.Response:
        status = next(statuses)
        if status != 200:
            return httpx2.Response(status, json={"error": {"code": status}})
        return httpx2.Response(
            200, json={"data": [{"index": 0, "embedding": [0.1, 0.2]}], "model": "baai/bge-m3"}
        )

    provider = openrouter.OpenRouterProvider("key", "https://example.invalid/api/v1", 5)
    provider._client = provider._client.with_options(
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler))
    )
    assert provider.embed(["x"], model="baai/bge-m3").vectors == [[0.1, 0.2]]


def test_tc_idx_003_permanent_errors_are_not_retried(monkeypatch):
    import httpx2

    from controlled_copy.providers import openrouter
    from controlled_copy.providers.base import ProviderError

    calls = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        return httpx2.Response(400, json={"error": {"code": 400}})

    provider = openrouter.OpenRouterProvider("key", "https://example.invalid/api/v1", 5)
    provider._client = provider._client.with_options(
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler))
    )
    with pytest.raises(ProviderError):
        provider.embed(["x"], model="baai/bge-m3")
    assert len(calls) == 1


def test_tc_idx_003_error_in_a_200_body_is_retried_when_transient(monkeypatch):
    import httpx2

    from controlled_copy.providers import openrouter

    monkeypatch.setattr(openrouter, "RETRY_BACKOFF", (0.0, 0.0))
    replies = iter(
        [
            httpx2.Response(200, json={"error": {"code": 502, "message": "upstream"}}),
            httpx2.Response(200, json={"data": [{"index": 0, "embedding": [1.0]}]}),
        ]
    )
    provider = openrouter.OpenRouterProvider("key", "https://example.invalid/api/v1", 5)
    provider._client = provider._client.with_options(
        http_client=httpx2.Client(transport=httpx2.MockTransport(lambda request: next(replies)))
    )
    assert provider.embed(["x"], model="baai/bge-m3").vectors == [[1.0]]


def test_tc_idx_003_retries_stop_at_the_time_limit(monkeypatch):
    import time

    import httpx2

    from controlled_copy.providers import openrouter
    from controlled_copy.providers.base import ProviderError

    monkeypatch.setattr(openrouter, "RETRY_BACKOFF", (2.0, 2.0))
    calls = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        return httpx2.Response(503, json={"error": {"code": 503}})

    provider = openrouter.OpenRouterProvider("key", "https://example.invalid/api/v1", 1.5)
    provider._client = provider._client.with_options(
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler))
    )
    started = time.monotonic()
    with pytest.raises(ProviderError):
        provider.embed(["x"], model="baai/bge-m3")
    assert len(calls) == 1, "a retry that cannot finish in time is not started"
    assert time.monotonic() - started < 1.0


def test_tc_idx_003_the_sdk_sends_the_privacy_fields_and_follows_no_redirect():
    """What actually leaves the app: OpenRouter's fields sit at the top level of the body, and a
    redirect is an error, not a second copy of the documents' text to another address."""
    import json

    import httpx2

    from controlled_copy.providers import openrouter
    from controlled_copy.providers.base import ProviderError

    sent = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx2.Response(307, headers={"Location": "https://elsewhere.invalid/"})

    provider = openrouter.OpenRouterProvider("key", "https://example.invalid/api/v1", 5)
    assert provider._client._client.follow_redirects is False
    provider._client = provider._client.with_options(
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler))
    )
    with pytest.raises(ProviderError):
        provider.embed(["one"], model="baai/bge-m3")
    with pytest.raises(ProviderError):
        provider.chat_json([], schema={}, schema_name="answer", model="m", timeout=5)
    assert [path for path, _ in sent] == ["/api/v1/embeddings", "/api/v1/chat/completions"]
    for _, body in sent:
        assert body["provider"]["zdr"] is True and body["provider"]["data_collection"] == "deny"
        assert "extra_body" not in body
    assert sent[0][1]["encoding_format"] == "float"
    assert sent[1][1]["usage"] == {"include": True} and sent[1][1]["max_tokens"] > 0
