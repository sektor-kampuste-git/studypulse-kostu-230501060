"""Yerel iz kaydı (ağ yok)."""

import json

import pytest
from conftest import FakeEmbedder, FakeLLM

from studypulse.llm import ProviderError
from studypulse.service import StudyService
from studypulse.tracing import TracingClient, cost_usd, mask


def test_trace_groups_calls_and_writes_jsonl(tmp_path):
    reply = json.dumps({"answer": "Cevap metni.", "confident": True})
    tracer = TracingClient(FakeLLM([reply]), tmp_path)
    service = StudyService(tracer, FakeEmbedder())
    service.use_general()
    with tracer.trace("asistan", "Bana ali@ornek.com adresinden yaz, 05321234567"):
        service.assistant("Fotosentez nedir?")
    trace = tracer.last
    assert len(trace.spans) == 1 and trace.tokens == 15 and trace.spans[0].prompt_version
    record = json.loads(next(tmp_path.glob("*.jsonl")).read_text(encoding="utf-8"))
    assert record["name"] == "asistan" and "<e-posta>" in record["user_input"] and "<telefon>" in record["user_input"]
    assert "sn · 1 çağrı · 15 token" in trace.summary()


def test_trace_records_errors_and_reraises(tmp_path):
    class Down:
        def complete(self, messages, *, json_mode=False):
            raise ProviderError("meşgul", transient=True, status=503)

    tracer = TracingClient(Down(), tmp_path)
    with pytest.raises(ProviderError), tracer.trace("sinav"):
        tracer.complete([{"role": "user", "content": "x"}])
    assert tracer.last.error == "ProviderError" and tracer.last.spans[0].error == "ProviderError 503"


def test_mask_and_cost():
    assert mask("TCKN 12345678901, IBAN TR12 0006 1005 1978 6457 8413 26") == "TCKN <tckn>, IBAN <iban>"
    assert cost_usd("gemini-3.1-flash-lite", 1_000_000, 1_000_000) == pytest.approx(1.75)


def test_retry_reason_is_recorded(tmp_path):
    from studypulse.llm import generate_structured
    from studypulse.schemas import GeneralAnswer

    bad = json.dumps({"answer": "", "confident": True})
    good = json.dumps({"answer": "Düzgün cevap.", "confident": True})
    tracer = TracingClient(FakeLLM([bad, good]), tmp_path)
    with tracer.trace("asistan"):
        generate_structured(tracer, GeneralAnswer, "Sistem", "Soru")
    first, second = tracer.last.spans
    assert first.retry_reason is None and second.retry_reason and "answer" in second.retry_reason
