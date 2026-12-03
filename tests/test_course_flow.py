"""Ders oluşturma → soru bankası → günlük test → alev akışı (bellek içi depo, sahte model)."""

import json
from datetime import date, timedelta

import pytest
from conftest import FakeEmbedder, FakeLLM

from studypulse.features.daily import FlameState
from studypulse.service import StudyService
from studypulse.storage import Answer, InMemoryRepository

TODAY = date(2026, 12, 3)


def quiz_json(n, page=1):
    questions = [
        {
            "question": f"Hipervizör ile ilgili soru {i}?",
            "options": ["Tip 1", "Tip 2", "Konteyner", "Sanal ağ"],
            "correct_index": i % 4,
            "explanation": "Notlarda tip 1 donanım üzerinde çalışır.",
            "source": {"file": "ornek_ders.pdf", "page": page},
        }
        for i in range(n)
    ]
    return json.dumps({"topic": "Sanallaştırma", "questions": questions})


def test_course_creation_builds_and_saves_question_bank(sample_pdf_bytes):
    llm = FakeLLM([quiz_json(10), quiz_json(10, page=2)])
    service, repo = StudyService(llm, FakeEmbedder()), InMemoryRepository()
    report = service.create_course(
        repo, "Bulut", TODAY + timedelta(days=7), [("ornek_ders.pdf", sample_pdf_bytes)], TODAY,
        bank_size=20,
    )
    assert report.questions == 20
    assert len(repo.list_questions(report.course.id)) == 20
    assert service.has_notes  # aynı notlarla özet de çıkarılabilir


def test_question_citing_unknown_page_is_retried(sample_pdf_bytes):
    llm = FakeLLM([quiz_json(10, page=99), quiz_json(10, page=1)])
    service, repo = StudyService(llm, FakeEmbedder()), InMemoryRepository()
    report = service.create_course(
        repo, "Bulut", TODAY + timedelta(days=3), [("ornek_ders.pdf", sample_pdf_bytes)], TODAY,
        bank_size=10,
    )
    assert report.questions == 10
    assert "s. 99" in llm.received[1][-1]["content"]


def test_exam_date_in_the_past_is_rejected(sample_pdf_bytes):
    service = StudyService(FakeLLM([]), FakeEmbedder())
    with pytest.raises(ValueError, match="bugünden sonra"):
        service.create_course(
            InMemoryRepository(), "Bulut", TODAY, [("ornek_ders.pdf", sample_pdf_bytes)], TODAY
        )


def test_finishing_daily_test_lights_the_flame(sample_pdf_bytes):
    llm = FakeLLM([quiz_json(10)])
    service, repo = StudyService(llm, FakeEmbedder()), InMemoryRepository()
    course = service.create_course(
        repo, "Bulut", TODAY + timedelta(days=5), [("ornek_ders.pdf", sample_pdf_bytes)], TODAY,
        bank_size=10,
    ).course
    assert service.flame(repo, course, TODAY).state is FlameState.WAITING

    daily = service.daily_questions(repo, course)
    answers = [Answer(s.id, 0, s.question.correct_index == 0) for s in daily]
    service.submit_daily(repo, course, answers, TODAY)

    status = service.flame(repo, course, TODAY)
    assert status.state is FlameState.BURNING and status.streak == 1
    assert len(llm.received) == 1  # günlük test için modele hiç gidilmedi
