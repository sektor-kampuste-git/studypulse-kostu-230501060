"""Gömme istemcisi geçici hatada (429) bekleyip yeniden dener; kalıcı hatada kodu söyler."""

import pytest

openai = pytest.importorskip("openai")
httpx = pytest.importorskip("httpx")

from studypulse.config import Settings
from studypulse.llm.base import ProviderError
from studypulse.rag.embeddings import OpenAICompatibleEmbedder


def _err(code: int) -> openai.APIStatusError:
    request = httpx.Request("POST", "https://x/embeddings")
    return openai.APIStatusError("hata", response=httpx.Response(code, request=request), body=None)


class _Item:
    def __init__(self):
        self.embedding = [0.1, 0.2]


class _Resp:
    def __init__(self, n):
        self.data = [_Item() for _ in range(n)]
        self.usage = None


def _embedder(monkeypatch, outcomes):
    settings = Settings.from_env({"LLM_BASE_URL": "https://x/v1", "LLM_API_KEY": "a", "LLM_MODEL": "m", "EMBEDDING_MODEL": "e"})
    waits: list[float] = []
    emb = OpenAICompatibleEmbedder(settings, sleep=waits.append)
    calls = iter(outcomes)

    def create(model, input):  # noqa: A002 - SDK'nın parametre adı
        out = next(calls)
        if isinstance(out, Exception):
            raise out
        return _Resp(len(input))

    monkeypatch.setattr(emb._client.embeddings, "create", create)
    return emb, waits


def test_retries_after_rate_limit(monkeypatch):
    emb, waits = _embedder(monkeypatch, [_err(429), _err(429), "ok"])
    assert emb.embed(["a", "b"]).shape == (2, 2)
    assert waits == [5, 15]


def test_permanent_error_reports_code(monkeypatch):
    emb, waits = _embedder(monkeypatch, [_err(400)])
    with pytest.raises(ProviderError, match="kod 400"):
        emb.embed(["a"])
    assert waits == []


def test_gives_up_after_retries(monkeypatch):
    emb, waits = _embedder(monkeypatch, [_err(429)] * 5)
    with pytest.raises(ProviderError, match="kod 429"):
        emb.embed(["a"])
    assert waits == [5, 15, 30, 45]
