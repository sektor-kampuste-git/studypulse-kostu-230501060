"""Model kademesi ve hata çevirisi: yoğunlukta yedek modele geçilir, kalıcı hatada geçilmez."""

import json

import pytest
from conftest import FakeLLM

from studypulse.llm import FallbackClient, LLMResponse, ProviderError, generate_structured
from studypulse.schemas import SourceRef


class Busy:
    """Her çağrıda 503 veren sahte sağlayıcı."""

    calls = 0

    def complete(self, messages, *, json_mode=False):
        Busy.calls += 1
        raise ProviderError("Yapay zekâ servisi şu an yoğun.", transient=True, status=503)


class WrongKey:
    def complete(self, messages, *, json_mode=False):
        raise ProviderError("Servis isteği reddetti (kod 401).", transient=False, status=401)


VALID = json.dumps({"file": "notlar.pdf", "page": 2})


def test_busy_primary_falls_back_to_second_model():
    backup = FakeLLM([VALID])
    client = FallbackClient([Busy(), backup])
    result = generate_structured(client, SourceRef, "g", "g")
    assert result.value.page == 2 and client.fallbacks_used == 1


def test_permanent_error_is_not_retried_on_backup():
    backup = FakeLLM([VALID])
    with pytest.raises(ProviderError, match="401"):
        FallbackClient([WrongKey(), backup]).complete([{"role": "user", "content": "x"}])
    assert backup.received == []


def test_all_busy_raises_friendly_message():
    with pytest.raises(ProviderError, match="yoğun"):
        FallbackClient([Busy(), Busy()]).complete([])


def test_single_working_client_passes_through():
    response = FallbackClient([FakeLLM(["merhaba"])]).complete([])
    assert isinstance(response, LLMResponse) and response.text == "merhaba"
