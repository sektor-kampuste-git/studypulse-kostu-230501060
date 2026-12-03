"""Çalışma yöntemleri: Cornell notu, zihin haritası ve Materyallerim gruplaması (ağ yok)."""

import json

import pytest
from conftest import FakeEmbedder, FakeLLM, notes_service
from pydantic import ValidationError

from studypulse.features.export import cornell_to_pdf
from studypulse.schemas import CornellNote, MindMap
from studypulse.service import StudyService
from studypulse.storage import InMemoryRepository

SRC = {"file": "ornek_ders.pdf", "page": 2}
SUMMARY = "Hipervizörler sanal makineleri yönetir; tip 1 doğrudan donanımda, tip 2 bir işletim sistemi üzerinde çalışır."


def cornell(rows, summary=SUMMARY):
    return {"title": "Sanallaştırma", "rows": rows, "summary": summary}


def row(i, source=SRC):
    return {"cue": f"Soru {i}: hipervizör nedir?", "note": f"Sanal makineleri yöneten katmandır ({i}).", "source": source}


def mind_map(branches):
    return {"center": "Sanallaştırma", "branches": branches}


def branch(name, source=SRC):
    return {"name": name, "children": ["Tip 1", "Tip 2"], "source": source}


# --- Şema doğrulayıcıları -------------------------------------------------------------
def test_cornell_needs_unique_cues_and_enough_rows():
    with pytest.raises(ValidationError, match="iki kez"):
        CornellNote.model_validate(cornell([row(1)] * 4))
    with pytest.raises(ValidationError):
        CornellNote.model_validate(cornell([row(1), row(2), row(3)]))  # en az 4 satır
    with pytest.raises(ValidationError):
        CornellNote.model_validate(cornell([row(i) for i in range(4)], summary="Kısa."))


def test_mind_map_rejects_duplicate_branches_and_sentence_children():
    with pytest.raises(ValidationError, match="iki kez"):
        MindMap.model_validate(mind_map([branch("Türler"), branch("türler"), branch("Örnekler")]))
    long_child = {"name": "Türler", "children": ["x" * 120]}
    with pytest.raises(ValidationError, match="80 karakter"):
        MindMap.model_validate(mind_map([long_child, branch("A dalı"), branch("B dalı")]))


# --- Belgeden üretim ----------------------------------------------------------------
def test_cornell_from_document_retries_on_fake_page(sample_pdf_bytes):
    bad = json.dumps(cornell([row(i, {"file": "ornek_ders.pdf", "page": 99}) for i in range(5)]))
    good = json.dumps(cornell([row(i) for i in range(4)] + [row(9, None)]))
    service, llm, _, _ = notes_service([bad, good], sample_pdf_bytes)
    note = service.cornell("hipervizör").value
    assert len(note.rows) == 5 and note.rows[-1].source is None
    assert "s. 99" in llm.received[1][-1]["content"]  # hata modele geri bildirildi


def test_mind_map_must_be_mostly_grounded(sample_pdf_bytes):
    ungrounded = json.dumps(mind_map([branch(n, None) for n in ("A dalı", "B dalı", "C dalı", "D dalı")]))
    grounded = json.dumps(mind_map([branch(n) for n in ("A dalı", "B dalı", "C dalı")] + [branch("D dalı", None)]))
    service, llm, _, _ = notes_service([ungrounded, grounded], sample_pdf_bytes)
    result = service.mind_map("hipervizör")
    assert len(result.calls) == 2 and len(result.value.branches) == 4


# --- Genel bilgi modu --------------------------------------------------------------
def test_general_mode_needs_topic_and_no_sources():
    with_source = json.dumps(cornell([row(i) for i in range(4)]))
    clean = json.dumps(cornell([row(i, None) for i in range(4)]))
    service = StudyService(FakeLLM([with_source, clean]), FakeEmbedder())
    service.use_general()
    with pytest.raises(ValueError, match="konu"):
        service.cornell("")
    note = service.cornell("Fotosentez").value
    assert all(r.source is None for r in note.rows)


def test_general_mind_map():
    reply = json.dumps(mind_map([branch(n, None) for n in ("Evreler", "Girdiler", "Çıktılar")]))
    service = StudyService(FakeLLM([reply]), FakeEmbedder())
    service.use_general()
    assert service.mind_map("Fotosentez").value.center == "Sanallaştırma"


# --- Dışa aktarma ve kayıt -----------------------------------------------------------
def test_cornell_pdf_export():
    note = CornellNote.model_validate(cornell([row(i) for i in range(3)] + [row(5, None)]))
    pdf = cornell_to_pdf(note)
    assert pdf.startswith(b"%PDF") and len(pdf) > 1500


def test_new_kinds_are_saved_and_listed():
    repo = InMemoryRepository()
    course = repo.create_course("Kitaplığım")
    repo.save_item(course.id, "cornell", "Cornell: A", {})
    repo.save_item(course.id, "mindmap", "Harita: B", {})
    assert {i.kind for i in repo.list_items()} == {"cornell", "mindmap"}
