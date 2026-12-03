"""Özeti indirilebilir PDF'e çevirir.

Model çağrısı yapmaz; ekranda zaten üretilmiş özeti biçimlendirir. Bu yüzden indirme
işleminin token maliyeti sıfırdır. Türkçe karakterler için DejaVu yazı tipi kullanılır.
"""

from __future__ import annotations

import io
import re
from datetime import date
from pathlib import Path

from studypulse.schemas import CornellNote, Summary

FONT_DIR = Path(__file__).resolve().parents[3] / "assets" / "fonts"


def _inline(text: str) -> str:
    """Markdown **kalın** işaretini reportlab etiketine çevirir (metin önceden kaçışlanmıştır)."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)


def _register_fonts() -> None:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    if "SP" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("SP", str(FONT_DIR / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("SP-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))


def summary_to_pdf(summary: Summary, *, generated_on: date | None = None) -> bytes:
    """Özeti A4 PDF olarak döndürür; başlıklar, maddeler ve **kalın** korunur, sonda kaynak sayfalar."""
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
    src_style = ParagraphStyle("s", fontName="SP", fontSize=8.5, textColor=HexColor("#6B5E4F"))
    stamp = (generated_on or date.today()).strftime("%d.%m.%Y")
    h2_style = ParagraphStyle("h", fontName="SP-Bold", fontSize=12.5, leading=16, spaceBefore=10)
    bullet_style = ParagraphStyle("li", parent=body_style, leftIndent=14, bulletIndent=4, spaceBefore=3)
    story = [
        Paragraph(escape(summary.title), title_style),
        Paragraph(f"StudyPulse · {stamp} · Yapay zekâ ile üretilmiştir; notlarınızla karşılaştırın.", meta_style),
        Spacer(1, 0.3 * cm),
    ]
    for line in summary.body.splitlines():
        line = line.strip()
        if not line:
            continue
        text = _inline(escape(re.sub(r"^(#+\s*|[-*]\s+)", "", line)))
        if line.startswith("#"):
            story.append(Paragraph(text, h2_style))
        elif line[:2] in ("- ", "* "):
            story.append(Paragraph(text, bullet_style, bulletText="•"))
        else:
            story.append(Paragraph(text, body_style))
    pages = ", ".join(f"{escape(s.file)} s. {s.page}" for s in summary.sources)
    story += [Spacer(1, 0.3 * cm), Paragraph(f"Kaynak sayfalar: {pages}", src_style)]

    buffer = io.BytesIO()
    SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm, title=summary.title,
    ).build(story)
    return buffer.getvalue()


def cornell_to_pdf(note: CornellNote, *, generated_on: date | None = None) -> bytes:
    """Cornell notunu klasik üç bölmeli A4 sayfa olarak döndürür.

    Sol sütun ipuçları (~%30), sağ sütun notlar, en altta çerçeveli özet. Çıktı yazdırılıp
    sağ sütun kapatılarak kendini test etmek için kullanılabilir.
    """
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape

    _register_fonts()
    title_style = ParagraphStyle("t", fontName="SP-Bold", fontSize=16, leading=20, spaceAfter=4)
    meta_style = ParagraphStyle("m", fontName="SP", fontSize=8.5, textColor=HexColor("#7A7068"))
    head_style = ParagraphStyle("h", fontName="SP-Bold", fontSize=9, textColor=HexColor("#2747D9"))
    cue_style = ParagraphStyle("c", fontName="SP-Bold", fontSize=10.5, leading=14)
    note_style = ParagraphStyle("n", fontName="SP", fontSize=10.5, leading=14)
    src_style = ParagraphStyle("s", fontName="SP", fontSize=8, textColor=HexColor("#6B5E4F"))
    stamp = (generated_on or date.today()).strftime("%d.%m.%Y")

    width = A4[0] - 4.4 * cm
    rows = [[Paragraph("İPUÇLARI / SORULAR", head_style), Paragraph("NOTLAR", head_style)]]
    for row in note.rows:
        cell = [Paragraph(_inline(escape(row.note)), note_style)]
        cell.append(Paragraph(
            f"{escape(row.source.file)} · s. {row.source.page}" if row.source else "Model bilgisi · kontrol et",
            src_style,
        ))
        rows.append([Paragraph(escape(row.cue), cue_style), cell])
    grid = Table(rows, colWidths=[width * 0.3, width * 0.7])
    grid.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEAFTER", (0, 0), (0, -1), 1.2, HexColor("#2747D9")),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, HexColor("#D5DBE7")),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    summary_box = Table(
        [[Paragraph("ÖZET", head_style)], [Paragraph(_inline(escape(note.summary)), note_style)]],
        colWidths=[width],
    )
    summary_box.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1.2, HexColor("#2747D9")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story = [
        Paragraph(escape(note.title), title_style),
        Paragraph(f"StudyPulse · Cornell notu · {stamp} · Yapay zekâ ile üretilmiştir; notlarınızla "
                  "karşılaştırın.", meta_style),
        Spacer(1, 0.3 * cm), grid, Spacer(1, 0.5 * cm), summary_box,
    ]
    buffer = io.BytesIO()
    SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm, title=note.title,
    ).build(story)
    return buffer.getvalue()
