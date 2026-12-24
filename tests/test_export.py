"""PDF dışa aktarma testi: model çağrısı yok, Türkçe karakterler korunur."""

import io
from datetime import date

from pypdf import PdfReader

from studypulse.features.export import summary_to_pdf
from studypulse.schemas import Summary


def test_summary_pdf_keeps_turkish_text_headings_and_sources():
    body = ("Sanallaştırma tek makinede birden çok işletim sistemi çalıştırır. " * 4
            + "\n\n## Hipervizör türleri\n\n- **Tip 1** donanım üzerinde çalışır.\n")
    summary = Summary.model_validate({"title": "Ağ & Sanallaştırma", "body": body,
                                      "sources": [{"file": "hafta3.pdf", "page": 7}]})
    pdf = summary_to_pdf(summary, generated_on=date(2026, 12, 3))
    text = PdfReader(io.BytesIO(pdf)).pages[0].extract_text()
    assert "Ağ & Sanallaştırma" in text and "Hipervizör türleri" in text
    assert "Tip 1" in text and "**" not in text
    assert "hafta3.pdf s. 7" in text


def test_every_material_exports_to_pdf():
    """Sınav, kartlar, zihin haritası ve plan da PDF olarak indirilebilir (Türkçe karakterle)."""
    from studypulse.features.export import flashcards_to_pdf, mindmap_to_pdf, plan_to_pdf, quiz_to_pdf
    from studypulse.schemas import Flashcard, FlashcardSet, MindBranch, MindMap, Quiz, QuizQuestion

    src = {"file": "Hafta5.pdf", "page": 3}
    quiz = Quiz(topic="Sanallaştırma", questions=[
        QuizQuestion(question=f"Soru {i}: Tip 1 hipervizör nerede çalışır?",
                     options=["Donanım üstünde", "İşletim sistemi üstünde", "Tarayıcıda", "Bulutta"],
                     correct_index=0, explanation="Doğrudan donanım üzerinde çalışır.", source=src, topic=f"k{i}")
        for i in range(3)])
    deck = FlashcardSet(topic="Bulut", cards=[Flashcard(front=f"Kavram {i}", back="Altyapı hizmet olarak sunulur.",
                                                        source=src) for i in range(3)])
    mind_map = MindMap(center="Bulut", branches=[MindBranch(name=f"Dal {i}", children=["IaaS", "PaaS"])
                                                 for i in range(3)])
    days = [{"day": "2026-12-24", "review": False, "topics": [{"name": "Şema", "file": "H5.pdf", "pages": [1, 2]}]},
            {"day": "2026-12-25", "review": True, "topics": []}]
    for pdf in (quiz_to_pdf(quiz), flashcards_to_pdf(deck), mindmap_to_pdf(mind_map), plan_to_pdf(days)):
        assert pdf.startswith(b"%PDF") and len(pdf) > 1000
