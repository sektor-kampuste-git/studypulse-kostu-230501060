"""Üretilen materyalleri (özet, Cornell, sınav, kartlar, zihin haritası, plan) indirilebilir PDF'e çevirir.

Model çağrısı yapmaz; ekranda zaten üretilmiş özeti biçimlendirir. Bu yüzden indirme
işleminin token maliyeti sıfırdır. Türkçe karakterler için DejaVu yazı tipi kullanılır.
"""

from __future__ import annotations

import io
import re
from datetime import date
from pathlib import Path

from studypulse.schemas import CornellNote, FlashcardSet, MindMap, Quiz, Summary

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


# --- Sınav, kartlar, zihin haritası ve plan --------------------------------------------------
def _styles():
    from reportlab.lib.colors import HexColor
    from reportlab.lib.styles import ParagraphStyle

    _register_fonts()
    return {
        "title": ParagraphStyle("t", fontName="SP-Bold", fontSize=16, leading=20, spaceAfter=4),
        "meta": ParagraphStyle("m", fontName="SP", fontSize=8.5, textColor=HexColor("#7A7068")),
        "h": ParagraphStyle("h", fontName="SP-Bold", fontSize=12, leading=16, spaceBefore=10),
        "body": ParagraphStyle("b", fontName="SP", fontSize=10.5, leading=14, spaceBefore=3),
        "li": ParagraphStyle("li", fontName="SP", fontSize=10.5, leading=14, leftIndent=14, bulletIndent=4),
        "src": ParagraphStyle("s", fontName="SP", fontSize=8.5, textColor=HexColor("#6B5E4F")),
    }


def _source_text(source) -> str:
    from xml.sax.saxutils import escape

    if source is None:
        return "Model bilgisi · kontrol et"
    file, page = (source["file"], source["page"]) if isinstance(source, dict) else (source.file, source.page)
    return f"{escape(file)} · s. {page}"


def _build(title: str, kind: str, body: list, generated_on: date | None) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    from xml.sax.saxutils import escape

    s = _styles()
    stamp = (generated_on or date.today()).strftime("%d.%m.%Y")
    story = [
        Paragraph(escape(title), s["title"]),
        Paragraph(f"StudyPulse · {kind} · {stamp} · Yapay zekâ ile üretilmiştir; notlarınızla karşılaştırın.",
                  s["meta"]),
        Spacer(1, 0.3 * cm), *body,
    ]
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                      topMargin=2 * cm, bottomMargin=2 * cm, title=title).build(story)
    return buffer.getvalue()


def quiz_to_pdf(quiz: Quiz, title: str | None = None, *, generated_on: date | None = None) -> bytes:
    """Sınavı soru kâğıdı olarak verir; cevap anahtarı ve açıklamalar ayrı sayfada, sonda."""
    from reportlab.platypus import PageBreak, Paragraph
    from xml.sax.saxutils import escape

    s = _styles()
    letters = "ABCD"
    body: list = []
    for i, q in enumerate(quiz.questions, 1):
        body.append(Paragraph(f"<b>{i}.</b> {escape(q.question)}", s["h"]))
        body += [Paragraph(f"{letters[j]}) {escape(o)}", s["li"]) for j, o in enumerate(q.options)]
    body += [PageBreak(), Paragraph("Cevap anahtarı", s["title"])]
    for i, q in enumerate(quiz.questions, 1):
        flag = " · <i>şüpheli soru, kontrol et</i>" if getattr(q, "flag", None) else ""
        body.append(Paragraph(f"<b>{i}. {letters[q.correct_index]}</b> · {escape(q.explanation)}", s["body"]))
        body.append(Paragraph(_source_text(q.source) + flag, s["src"]))
    return _build(title or f"Sınav: {quiz.topic}", "Sınav", body, generated_on)


def flashcards_to_pdf(deck: FlashcardSet, *, generated_on: date | None = None) -> bytes:
    """Kartları iki sütunlu tablo olarak verir: ön yüz | arka yüz (kaynakla)."""
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, Table, TableStyle
    from xml.sax.saxutils import escape

    s = _styles()
    width = A4[0] - 4.4 * cm
    rows = [[Paragraph("<b>Ön yüz</b>", s["body"]), Paragraph("<b>Arka yüz</b>", s["body"])]]
    for c in deck.cards:
        rows.append([Paragraph(f"<b>{escape(c.front)}</b>", s["body"]),
                     [Paragraph(escape(c.back), s["body"]), Paragraph(_source_text(c.source), s["src"])]])
    grid = Table(rows, colWidths=[width * 0.35, width * 0.65], repeatRows=1)
    grid.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, HexColor("#D5DBE7")),
        ("BACKGROUND", (0, 0), (-1, 0), HexColor("#EEF1F5")),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return _build(f"Kartlar: {deck.topic}", "Bilgi kartları", [grid], generated_on)


def mindmap_to_pdf(mind_map: MindMap, *, generated_on: date | None = None) -> bytes:
    """Zihin haritasını girintili ana hat olarak verir: merkez → dallar → alt maddeler."""
    from reportlab.platypus import Paragraph
    from xml.sax.saxutils import escape

    s = _styles()
    body: list = []
    for b in mind_map.branches:
        body.append(Paragraph(escape(b.name), s["h"]))
        body += [Paragraph(escape(c), s["li"], bulletText="•") for c in b.children]
        body.append(Paragraph(_source_text(b.source), s["src"]))
    return _build(f"Zihin haritası: {mind_map.center}", "Zihin haritası", body, generated_on)


def plan_to_pdf(days: list[dict], title: str = "Çalışma planı", *, generated_on: date | None = None) -> bytes:
    """Gün gün çalışma planını verir (konu, dosya ve sayfalarla)."""
    from reportlab.platypus import Paragraph
    from xml.sax.saxutils import escape

    s = _styles()
    body: list = []
    for d in days:
        day = date.fromisoformat(d["day"])
        body.append(Paragraph(f"{day:%d.%m.%Y}", s["h"]))
        if not d["topics"]:
            body.append(Paragraph("Genel tekrar: yanlış yaptığın soruları ve bilgi kartlarını gözden geçir.",
                                  s["li"], bulletText="•"))
        for t in d["topics"]:
            pages = ", ".join(str(p) for p in t["pages"][:6])
            body.append(Paragraph(f"{escape(t['name'])} · {escape(t['file'])} · s. {pages}", s["li"], bulletText="•"))
    return _build(title, "Çalışma planı", body, generated_on)
