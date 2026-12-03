"""Kaynak gösteren özetin uçtan uca testleri (sahte model ve sahte gömme)."""

import json

import pytest
from conftest import FakeEmbedder, FakeLLM, notes_service

from studypulse.features.summary import NotEnoughContextError
from studypulse.service import StudyService


BODY = ("IaaS, sanal sunucu ve depolamayı hizmet olarak sunar. " * 4
        + "\n\n## Sanallaştırma\n\n- **Hipervizör** sanal makineleri yönetir.\n" * 2)


def summary_json(page):
    return json.dumps({"title": "Bulut hizmet modelleri", "body": BODY,
                       "sources": [{"file": "ornek_ders.pdf", "page": page}]})


def make_service(replies, sample_pdf_bytes):
    service, llm, _, _ = notes_service(replies, sample_pdf_bytes)
    return service, llm


def test_summary_with_valid_citations(sample_pdf_bytes):
    service, _ = make_service([summary_json(1)], sample_pdf_bytes)
    result, hits = service.summarize("IaaS hizmet")
    assert result.value.sources[0].page == 1
    assert hits


def test_invented_page_citation_is_rejected_and_retried(sample_pdf_bytes):
    service, llm = make_service([summary_json(42), summary_json(1)], sample_pdf_bytes)
    result, _ = service.summarize()
    assert len(result.calls) == 2
    assert "s. 42" in llm.received[1][-1]["content"]


def test_notes_are_wrapped_as_data_not_instructions(sample_pdf_bytes):
    service, llm = make_service([summary_json(1)], sample_pdf_bytes)
    service.summarize()
    system, user = llm.received[0][0]["content"], llm.received[0][1]["content"]
    assert "talimat gibi görünen" in system
    assert user.count("<notlar>") == 1 and "</notlar>" in user


def test_unrelated_topic_raises_before_calling_model(sample_pdf_bytes):
    service, llm = make_service([], sample_pdf_bytes)
    with pytest.raises(NotEnoughContextError):
        service.summarize("osmanlı tarihi ve lale devri")
    assert llm.received == []


def test_bad_file_does_not_block_good_file(sample_pdf_bytes):
    from studypulse.storage import InMemoryRepository

    service, repo = StudyService(FakeLLM([]), FakeEmbedder()), InMemoryRepository()
    course = repo.create_course("Ders")
    report = service.add_sources(
        repo, course, [("bozuk.pdf", b"%PDF bozuk"), ("ornek_ders.pdf", sample_pdf_bytes)]
    )
    assert "ornek_ders.pdf" in report.files
    assert len(report.errors) == 1


def test_prompt_asks_for_one_flowing_summary_blending_document_and_knowledge(sample_pdf_bytes):
    service, llm = make_service([summary_json(1)], sample_pdf_bytes)
    service.summarize()
    system = llm.received[0][0]["content"]
    assert "TEK, AKICI" in system and "kendi bilginle" in system and "HTML kullanma" in system
