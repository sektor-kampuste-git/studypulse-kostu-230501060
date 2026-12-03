"""Doğrulama çağrısı ve zayıf konu raporu (ağ yok)."""

import json

from conftest import FakeEmbedder, FakeLLM, notes_service

from studypulse.features.report import weak_topics
from studypulse.features.verify import suspicious_rate
from studypulse.llm import ProviderError
from studypulse.schemas import Quiz
from studypulse.service import StudyService
from studypulse.storage import InMemoryRepository

SRC = {"file": "ornek_ders.pdf", "page": 1}


def quiz_json(n, source=None, topics=None):
    qs = [
        {
            "question": f"Örnek soru numarası {i}?",
            "options": ["Birinci", "İkinci", "Üçüncü", "Dördüncü"],
            "correct_index": i % 4,
            "explanation": "Kısa açıklama metni.",
            "source": source,
            "topic": (topics or ["Konu A", "Konu B"])[i % len(topics or [0, 0])],
        }
        for i in range(n)
    ]
    return json.dumps({"topic": "Sınav", "questions": qs})


def review_json(n, bad=()):
    return json.dumps({"checks": [
        {"index": i, "ok": i not in bad, "problem": "B şıkkı da doğru." if i in bad else None} for i in range(n)
    ]})


def general_service(replies):
    service = StudyService(FakeLLM(replies), FakeEmbedder())
    service.use_general()
    return service


# --- Doğrulama çağrısı --------------------------------------------------------------
def test_verification_flags_suspicious_questions():
    service = general_service([quiz_json(10), review_json(10, bad={2, 7})])
    result = service.quiz("Termodinamik")
    quiz = result.value
    assert quiz.verified is True and len(result.calls) == 2
    assert [i for i, q in enumerate(quiz.questions) if q.flag] == [2, 7]
    assert suspicious_rate([quiz]) == (2, 10)


def test_verification_must_cover_every_question_once():
    missing = json.dumps({"checks": [{"index": i, "ok": True} for i in range(9)]})
    service = general_service([quiz_json(10), missing, review_json(10)])
    quiz = service.quiz("Termodinamik").value
    assert quiz.verified and not any(q.flag for q in quiz.questions)


def test_flag_requires_reason_and_model_cannot_preflag():
    no_reason = json.dumps({"checks": [{"index": i, "ok": i != 0} for i in range(10)]})
    preflagged = json.loads(quiz_json(10))
    preflagged["questions"][0]["flag"] = "kendimi işaretledim"
    service = general_service([json.dumps(preflagged), no_reason, review_json(10)])
    quiz = service.quiz("Termodinamik").value
    assert quiz.questions[0].flag is None  # üretici modelin yazdığı flag silinir


def test_quiz_still_shown_when_verification_fails():
    class Busy(FakeLLM):
        def complete(self, messages, *, json_mode=False):
            if len(self.received) == 1:
                raise ProviderError("meşgul", transient=True)
            return super().complete(messages, json_mode=json_mode)

    service = StudyService(Busy([quiz_json(10)]), FakeEmbedder())
    service.use_general()
    quiz = service.quiz("Termodinamik").value
    assert quiz.verified is False and len(quiz.questions) == 10
    assert suspicious_rate([quiz]) == (0, 0)  # doğrulanmamış sınav orana katılmaz


def test_document_quiz_is_verified_against_same_notes(sample_pdf_bytes):
    service, llm, _, _ = notes_service([quiz_json(10, source=SRC), review_json(10)], sample_pdf_bytes)
    service.quiz("IaaS hizmet")
    verifier_input = llm.received[1][-1]["content"]
    assert "<notlar>" in verifier_input and "<sinav>" in verifier_input


# --- Zayıf konu raporu ---------------------------------------------------------------
def test_weak_topic_report_ranks_and_skips_suspicious():
    quiz = Quiz.model_validate(json.loads(quiz_json(4, topics=["Lenz yasası", "Faraday"])))
    quiz.questions[1].flag = "şüpheli"
    repo = InMemoryRepository()
    course = repo.create_course("Kitaplığım")
    # Lenz (0, 2) yanlış; Faraday: 1 şüpheli (sayılmaz), 3 doğru
    choices = [(q.correct_index + 1) % 4 if i in (0, 2) else q.correct_index for i, q in enumerate(quiz.questions)]
    assert StudyService.record_attempt(repo, course.id, quiz, choices, "lib/ders.pdf") == 2
    stats = StudyService.weak_topics(repo)
    assert [(s.topic, s.correct, s.total) for s in stats] == [("Lenz yasası", 0, 2), ("Faraday", 1, 1)]
    assert stats[0].weak and not stats[1].weak and stats[0].doc_key == "lib/ders.pdf"


def test_weak_topics_merge_case_insensitively():
    attempts = [{"answers": [{"topic": "lenz Yasası", "correct": True, "suspect": False}]},
                {"answers": [{"topic": "Lenz yasası", "correct": False, "suspect": False}]}]
    stats = weak_topics(attempts)
    assert len(stats) == 1 and stats[0].total == 2


def test_draft_then_check_in_background_thread():
    from concurrent.futures import ThreadPoolExecutor

    from studypulse.tracing import TracingClient

    tracer = TracingClient(FakeLLM([quiz_json(10), review_json(10, bad={4})]))
    service = StudyService(tracer, FakeEmbedder())
    service.use_general()
    with tracer.trace("sinav"):
        draft, context = service.draft_quiz("Termodinamik")
    assert draft.value.verified is None and tracer.last.name == "sinav"

    def background():
        with tracer.trace("dogrulama"):
            return service.check_quiz(draft, context).value

    checked = ThreadPoolExecutor(1).submit(background).result()
    assert checked.verified and checked.questions[4].flag
    assert tracer.last.name == "sinav"  # arka plan işi ana iş parçacığının izini bozmaz
