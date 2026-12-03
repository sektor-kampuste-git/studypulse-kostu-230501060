"""Özeti indirilebilir PDF'e çevirir.

Model çağrısı yapmaz; ekranda zaten üretilmiş özeti biçimlendirir. Bu yüzden indirme
işleminin token maliyeti sıfırdır. Türkçe karakterler için DejaVu yazı tipi kullanılır.
"""

from __future__ import annotations

import io
from datetime import date
from pathlib import Path

from studypulse.schemas import Summary

FONT_DIR = Path(__file__).resolve().parents[3] / "assets" / "fonts"


def _register_fonts() -> None:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    if "SP" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("SP", str(FONT_DIR / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("SP-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))


def summary_to_pdf(summary: Summary, *, generated_on: date | None = None) -> bytes:
    """Özeti A4 PDF olarak döndürür; her maddenin altında kaynağı yazılır."""
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    from xml.sax.saxutils import escape

    _register_fonts()
    title_style = ParagraphStyle("t", fontName="SP-Bold", fontSize=16, leading=20, spaceAfter=4)
    meta_style = ParagraphStyle("m", fontName="SP", fontSize=8.5, textColor=HexColor("#7A7068"))
    body_style = ParagraphStyle("b", fontName="SP", fontSize=11, leading=15, spaceBefore=8)
    src_style = ParagraphStyle(
        "s", fontName="SP", fontSize=8.5, textColor=HexColor("#6B5E4F"), leftIndent=14
    )

    extra_style = ParagraphStyle(
        "e", fontName="SP", fontSize=9.5, leading=13, leftIndent=14, spaceBefore=3,
        textColor=HexColor("#3F3A35"), backColor=HexColor("#F0EBE3"), borderPadding=4,
    )

    stamp = (generated_on or date.today()).strftime("%d.%m.%Y")
    story = [
        Paragraph(escape(summary.title), title_style),
        Paragraph(f"StudyPulse · {stamp} · Yapay zekâ ile üretilmiştir; notlarınızla karşılaştırın.", meta_style),
        Spacer(1, 0.4 * cm),
    ]
    for i, point in enumerate(summary.points, start=1):
        story.append(Paragraph(f"{i}. {escape(point.text)}", body_style))
        sources = ", ".join(f"{escape(s.file)} s. {s.page}" for s in point.sources)
        story.append(Paragraph(f"Kaynak: {sources}", src_style))
        if point.explanation:
            story.append(
                Paragraph(f"Ek açıklama (notlarda yok): {escape(point.explanation)}", extra_style)
            )

    buffer = io.BytesIO()
    SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm, title=summary.title,
    ).build(story)
    return buffer.getvalue()
