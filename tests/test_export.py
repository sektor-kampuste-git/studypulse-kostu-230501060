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
