"""PDF dışa aktarma testi: model çağrısı yok, Türkçe karakterler korunur."""

import io
from datetime import date

from pypdf import PdfReader

from studypulse.features.export import summary_to_pdf
from studypulse.schemas import Summary


def test_summary_pdf_keeps_turkish_text_and_sources():
    point = {"text": "Sanallaştırma, tek makinede çok işletim sistemi çalıştırır.",
             "sources": [{"file": "hafta3.pdf", "page": 7}],
             "explanation": "Bir binada birden çok daire olması gibi düşünebilirsin."}
    summary = Summary.model_validate({"title": "Ağ & Sanallaştırma", "points": [point] * 3})
    pdf = summary_to_pdf(summary, generated_on=date(2026, 12, 3))
    text = PdfReader(io.BytesIO(pdf)).pages[0].extract_text()
    assert "Sanallaştırma" in text and "Ağ & Sanallaştırma" in text
    assert "hafta3.pdf s. 7" in text
    assert "notlarda yok" in text
