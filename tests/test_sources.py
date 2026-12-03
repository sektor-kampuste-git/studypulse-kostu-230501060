"""Kalıcı kaynaklar: ders yeni bir oturumda açılınca notlar hazır olmalı (bellek içi depo ile)."""

from datetime import date, timedelta

from conftest import FakeEmbedder, FakeLLM
from test_course_flow import quiz_json
from test_summary import summary_json

from studypulse.service import StudyService
from studypulse.storage import InMemoryRepository

TODAY = date(2026, 12, 3)


def make_course(repo, sample_pdf_bytes):
    service = StudyService(FakeLLM([quiz_json(10)]), FakeEmbedder())
    return service.create_course(
        repo, "Bulut", TODAY + timedelta(days=5), [("ornek_ders.pdf", sample_pdf_bytes)], TODAY,
        bank_size=10,
    ).course


def test_new_session_can_summarize_without_reupload(sample_pdf_bytes):
    repo = InMemoryRepository()
    course = make_course(repo, sample_pdf_bytes)

    fresh = StudyService(FakeLLM([summary_json(1)]), FakeEmbedder())  # yeni tarayıcı oturumu
    assert not fresh.has_notes
    fresh.open_course(repo, course)
    assert fresh.has_notes
    result, hits = fresh.summarize("IaaS hizmet")
    assert hits[0].chunk.file == "ornek_ders.pdf"


def test_sources_are_listed_and_deletable(sample_pdf_bytes):
    repo = InMemoryRepository()
    course = make_course(repo, sample_pdf_bytes)
    [info] = repo.list_sources(course.id)
    assert (info.file, info.pages) == ("ornek_ders.pdf", 2)
    repo.delete_source(course.id, "ornek_ders.pdf")
    assert repo.list_sources(course.id) == []


def test_readding_same_file_replaces_instead_of_duplicating(sample_pdf_bytes):
    repo = InMemoryRepository()
    course = make_course(repo, sample_pdf_bytes)
    service = StudyService(FakeLLM([]), FakeEmbedder())
    service.add_sources(repo, course, [("ornek_ders.pdf", sample_pdf_bytes), ("ek.txt", "Lenz yasası akı değişimine karşı koyar.".encode())])
    files = {s.file: s.chunks for s in repo.list_sources(course.id)}
    assert files == {"ek.txt": 1, "ornek_ders.pdf": 2}


def test_unchecked_sources_are_excluded_from_search(sample_pdf_bytes):
    repo = InMemoryRepository()
    course = make_course(repo, sample_pdf_bytes)
    service = StudyService(FakeLLM([]), FakeEmbedder())
    service.add_sources(repo, course, [("ek.txt", "Hipervizör sanal makine çalıştırır.".encode())])
    service.open_course(repo, course, files=["ek.txt"])
    hits = service._retriever.retrieve("hipervizör", k=5)
    assert {h.chunk.file for h in hits} == {"ek.txt"}
