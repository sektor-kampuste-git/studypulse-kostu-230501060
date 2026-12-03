"""Sohbet, bilgi kartları ve çalışma planı testleri (sahte model, ağ yok)."""

import json
from datetime import date, timedelta

import pytest
from conftest import FakeEmbedder, FakeLLM
from pydantic import ValidationError

from studypulse.features.plan import schedule
from studypulse.schemas import ChatAnswer, FlashcardSet, Topic
from studypulse.service import StudyService

SRC = {"file": "ornek_ders.pdf", "page": 2}


def service_with(replies, sample_pdf_bytes):
    llm = FakeLLM(replies)
    service = StudyService(llm, FakeEmbedder())
    service.add_files([("ornek_ders.pdf", sample_pdf_bytes)])
    return service, llm


def test_chat_answer_cites_pages(sample_pdf_bytes):
    reply = json.dumps({"found": True, "answer": "Tip 1 hipervizör donanım üzerinde çalışır.", "sources": [SRC]})
    service, _ = service_with([reply], sample_pdf_bytes)
    result, hits = service.ask("Tip 1 hipervizör nerede çalışır?")
    assert result.value.found and result.value.sources[0].page == 2


def test_chat_off_topic_question_does_not_call_model(sample_pdf_bytes):
    service, llm = service_with([], sample_pdf_bytes)
    result, hits = service.ask("Lale devri hangi padişah döneminde?")
    assert result is None and llm.received == []


def test_chat_rejects_invented_page_and_retries(sample_pdf_bytes):
    bad = json.dumps({"found": True, "answer": "Cevap metni.", "sources": [{"file": "ornek_ders.pdf", "page": 9}]})
    good = json.dumps({"found": True, "answer": "Cevap metni.", "sources": [SRC]})
    service, llm = service_with([bad, good], sample_pdf_bytes)
    result, _ = service.ask("hipervizör sanal makine")
    assert len(result.calls) == 2 and "s. 9" in llm.received[1][-1]["content"]


def test_found_answer_without_source_is_invalid():
    with pytest.raises(ValidationError):
        ChatAnswer(found=True, answer="Kaynaksız cevap", sources=[])
    assert ChatAnswer(found=False, answer="Notlarda yok.").sources == []


def test_chat_rejects_empty_or_too_long_question(sample_pdf_bytes):
    service, _ = service_with([], sample_pdf_bytes)
    with pytest.raises(ValueError):
        service.ask("   ")
    with pytest.raises(ValueError):
        service.ask("a" * 600)


def test_flashcards_must_have_unique_fronts():
    card = {"front": "IaaS", "back": "Altyapı hizmet olarak sunulur.", "source": SRC}
    with pytest.raises(ValidationError, match="iki kart"):
        FlashcardSet.model_validate({"topic": "Bulut", "cards": [card, card, card]})


def test_flashcards_generated_from_notes(sample_pdf_bytes):
    cards = [{"front": f"Kavram {i}", "back": "Tanım metni burada.", "source": SRC} for i in range(4)]
    service, _ = service_with([json.dumps({"topic": "Sanallaştırma", "cards": cards})], sample_pdf_bytes)
    assert len(service.flashcards("hipervizör").value.cards) == 4


def topics(*weights):
    return [Topic(name=f"Konu {i}", file="f.pdf", pages=[i + 1], weight=w) for i, w in enumerate(weights)]


def test_plan_spreads_topics_and_keeps_last_day_for_review():
    start = date(2026, 12, 3)
    plan = schedule(topics(2, 2, 2, 2), start, start + timedelta(days=5))
    assert len(plan) == 5
    assert plan[-1].review and not plan[-1].topics
    assert sum(len(d.topics) for d in plan) == 4
    assert all(len(d.topics) == 1 for d in plan[:4])


def test_plan_with_few_days_puts_several_topics_per_day():
    start = date(2026, 12, 3)
    plan = schedule(topics(1, 3, 2, 1, 2, 3), start, start + timedelta(days=3))
    assert sum(len(d.topics) for d in plan) == 6
    assert plan[-1].review


def test_plan_rejects_past_exam():
    with pytest.raises(ValueError):
        schedule(topics(1, 1), date(2026, 12, 3), date(2026, 12, 3))
