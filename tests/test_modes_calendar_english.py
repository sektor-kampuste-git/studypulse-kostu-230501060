"""Kaynak modları (not / yapıştır / genel), sınav takvimi, ders programı ve İngilizce alevi."""

import json
from datetime import date, time, timedelta

import pytest
from conftest import FakeEmbedder, FakeLLM, notes_service

from studypulse.features.english import english_streak
from studypulse.service import StudyService
from studypulse.storage import InMemoryRepository, today_tr

TODAY = today_tr()


def quiz_json(n, source=None, topic="Konu"):
    qs = [
        {
            "question": f"Örnek soru numarası {i}?",
            "options": ["Birinci", "İkinci", "Üçüncü", "Dördüncü"],
            "correct_index": i % 4,
            "explanation": "Kısa açıklama metni.",
            "source": source,
        }
        for i in range(n)
    ]
    return json.dumps({"topic": topic, "questions": qs})


# --- Genel bilgi modu ----------------------------------------------------------------
def test_general_mode_answers_without_sources():
    reply = json.dumps({"answer": "Lenz yasası akı değişimine karşı koyan akımı anlatır.", "confident": True})
    service = StudyService(FakeLLM([reply]), FakeEmbedder())
    answer = service.assistant("Lenz yasası nedir?")
    assert answer.general and answer.confident and answer.sources == []


def test_general_quiz_needs_exactly_ten_questions():
    llm = FakeLLM([quiz_json(7), quiz_json(10)])
    result = StudyService(llm, FakeEmbedder()).quiz("Termodinamik", check=False)
    assert len(result.value.questions) == 10 and len(result.calls) == 2
    assert "tam olarak 10" in llm.received[1][-1]["content"]


def test_general_mode_has_no_summary():
    with pytest.raises(ValueError, match="kaynağa dayanır"):
        StudyService(FakeLLM([]), FakeEmbedder()).summarize("x")


def test_general_quiz_requires_topic():
    with pytest.raises(ValueError):
        StudyService(FakeLLM([]), FakeEmbedder()).quiz("  ")


# --- Notlar modunda kaynaksız soru reddedilir -----------------------------------------
def test_notes_quiz_rejects_questions_without_source(sample_pdf_bytes):
    good = quiz_json(10, source={"file": "ornek_ders.pdf", "page": 1})
    service, llm, _, _ = notes_service([quiz_json(10), good], sample_pdf_bytes)
    result = service.quiz("IaaS hizmet", check=False)
    assert len(result.calls) == 2 and "source" in llm.received[1][-1]["content"]


# --- Kitaplık: ders adı gerekmez, metin de belge olarak kaydedilir -----------------------
def test_documents_go_to_library_without_course_name(sample_pdf_bytes):
    repo, service = InMemoryRepository(), StudyService(FakeLLM([]), FakeEmbedder())
    service.add_documents(repo, [("ornek_ders.pdf", sample_pdf_bytes)])
    service.add_text(repo, "Kapasitör notu",
                     "Kapasitör iki iletken levha arasında elektrik yükü depolayan devre elemanıdır.")
    assert [d.file for d in service.documents(repo)] == ["Kapasitör notu.txt", "ornek_ders.pdf"]
    assert service.courses(repo) == []  # gizli kitaplık ders listesinde görünmez


def test_selected_document_limits_search(sample_pdf_bytes):
    repo, service = InMemoryRepository(), StudyService(FakeLLM([]), FakeEmbedder())
    service.add_documents(repo, [("ornek_ders.pdf", sample_pdf_bytes)])
    service.add_text(repo, "Not", "Hipervizör sanal makine çalıştırır ve kaynakları paylaştırır.")
    doc = next(d for d in service.documents(repo) if d.file == "Not.txt")
    service.use_document(repo, doc)
    hits = service._retriever.retrieve("hipervizör", k=5)
    assert {h.chunk.file for h in hits} == {"Not.txt"}


def test_too_short_text_is_rejected():
    with pytest.raises(ValueError):
        StudyService(FakeLLM([]), FakeEmbedder()).add_text(InMemoryRepository(), "Başlık", "kısa")


# --- Haftalık tablo ---------------------------------------------------------------------
def test_timetable_creates_courses_and_merges_blocks():
    repo, service = InMemoryRepository(), StudyService(FakeLLM([]), FakeEmbedder())
    grid = {(0, 9): "Fizik II", (0, 10): "Fizik II", (0, 13): "Etnobotanik", (2, 9): " "}
    assert service.save_timetable(repo, grid) == 3
    assert {c.name for c in service.courses(repo)} == {"Fizik II", "Etnobotanik"}
    blocks = service.day_blocks(repo, 0)
    assert blocks == [("Fizik II", time(9), time(11)), ("Etnobotanik", time(13), time(14))]
    assert service.timetable(repo)[(0, 10)] == "Fizik II"
    service.save_timetable(repo, {(1, 8): "fizik ii"})  # yeniden kaydetmek eskisini siler
    assert service.day_blocks(repo, 0) == [] and len(service.courses(repo)) == 2


# --- Sınav takvimi ve program ----------------------------------------------------------
def test_exam_and_schedule_rules():
    repo = InMemoryRepository()
    course = repo.create_course("Fizik II")
    repo.add_exam(course.id, "Final", TODAY + timedelta(days=40))
    repo.add_exam(course.id, "Vize", TODAY + timedelta(days=7))
    assert [e.kind for e in repo.list_exams()] == ["Vize", "Final"]
    with pytest.raises(ValueError):
        repo.add_exam(course.id, "Vize", TODAY - timedelta(days=1))
    with pytest.raises(ValueError):
        repo.add_exam(course.id, "Sözlü sınav", TODAY + timedelta(days=3))
    repo.add_schedule(course.id, 2, time(9), time(10, 50), "Amfi 2")
    with pytest.raises(ValueError):
        repo.add_schedule(course.id, 2, time(11), time(10), "Amfi 2")
    assert repo.list_schedule()[0].room == "Amfi 2"


def test_plan_uses_selected_exam(sample_pdf_bytes):
    topics = {"topics": [{"name": "İndüksiyon", "file": "ornek_ders.pdf", "pages": [1], "weight": 2},
                         {"name": "Hipervizör", "file": "ornek_ders.pdf", "pages": [2], "weight": 1}]}
    service, _, repo, course = notes_service([json.dumps(topics)], sample_pdf_bytes)
    exam = repo.add_exam(course.id, "Vize", TODAY + timedelta(days=4))
    _, days = service.study_plan(repo, course, exam, TODAY)
    assert len(days) == 4 and days[-1].review


# --- İngilizce ve alev -------------------------------------------------------------------
def test_english_quiz_and_flame():
    repo = InMemoryRepository()
    service = StudyService(FakeLLM([quiz_json(10, topic="B1 günlük İngilizce")]), FakeEmbedder())
    quiz = service.english_quiz("B1", TODAY).value
    assert service.streak(repo, TODAY).days == 0
    correct = service.submit_english(repo, TODAY, "B1", quiz, [q.correct_index for q in quiz.questions])
    assert correct == 10
    status = service.streak(repo, TODAY)
    assert status.done_today and status.days == 1 and status.lit


def test_english_level_is_validated():
    with pytest.raises(ValueError):
        StudyService(FakeLLM([]), FakeEmbedder()).english_quiz("Z9", TODAY)


def test_streak_rules():
    d = date(2026, 12, 3)  # Perşembe
    days = {d - timedelta(days=i) for i in (1, 2, 3)}
    s = english_streak(days, d)
    assert s.days == 3 and not s.done_today  # bugün henüz çözülmedi ama seri sürüyor
    assert english_streak(days, d + timedelta(days=1)).days == 0  # bir gün kaçtı
    assert [done for _, done in s.week][:4] == [True, True, True, False]


def test_quiz_asking_about_document_author_is_rejected(sample_pdf_bytes):
    src = {"file": "ornek_ders.pdf", "page": 1}
    bad = json.loads(quiz_json(10, source=src))
    bad["questions"][0]["question"] = "Bu ders notlarını hazırlayan öğretim üyesi kimdir?"
    service, llm, _, _ = notes_service([json.dumps(bad), quiz_json(10, source=src)], sample_pdf_bytes)
    result = service.quiz("", check=False)
    assert len(result.calls) == 2 and "üstverisini" in llm.received[1][-1]["content"]


def test_english_questions_are_generated_once_per_level_per_day():
    from datetime import timedelta

    from studypulse.features.english import DailyQuizCache

    cache = DailyQuizCache()
    calls = []

    def produce(tag):
        return lambda: calls.append(tag) or tag

    assert cache.get("A2", TODAY, produce("a")) == "a"
    assert cache.get("A2", TODAY, produce("b")) == "a"      # aynı gün, aynı seviye: yeniden üretilmez
    assert cache.get("C1", TODAY, produce("c")) == "c"      # başka seviye ayrı
    tomorrow = TODAY + timedelta(days=1)
    assert cache.get("A2", tomorrow, produce("d")) == "d"   # ertesi gün yeni sorular
    assert calls == ["a", "c", "d"] and len(cache) == 1     # dünün kayıtları silindi
