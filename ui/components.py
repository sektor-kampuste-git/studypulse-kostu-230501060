"""Tekrar kullanılan arayüz parçaları ("Kampüs" kimliği, E yerleşimi). İş mantığı içermez.

Model veya kullanıcıdan gelen her metin HTML'e konmadan önce ``html.escape`` ile kaçışlanır.
"""

from __future__ import annotations

import html
from datetime import date

import streamlit as st

from studypulse.features.english import Streak
from studypulse.schemas import QuizQuestion

BLUE, FLAME, INK, MUTED = "#2747D9", "#F06A2A", "#141A2B", "#5A6275"
COURSE_COLORS = ["#B4441A", "#2747D9", "#166534", "#6B21A8", "#8A5A00", "#0F766E"]
GENERAL_TAG = '<span class="sp-gen">Genel bilgi · kontrol et</span>'

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap');
.stApp, .stApp p, .stApp label, .stApp button, .stApp input, .stApp textarea,
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp li,
.stApp [data-testid="stMarkdownContainer"] {font-family: 'Manrope', sans-serif;}
.block-container {max-width: 1320px; padding-top: 1.6rem;}
[data-testid="stSidebar"] {background: #FFFFFF; border-right: 1px solid #E2E6EF;}
[data-testid="stSidebar"] .block-container, [data-testid="stSidebarUserContent"] {padding-top: 1rem;}

.sp-brand {font-size: 22px; font-weight: 800; letter-spacing: -0.02em; color: #141A2B; padding: 4px 0 8px;}
.sp-brand span {color: #2747D9;}
.sp-label {font-size: 11px; font-weight: 700; color: #5A6275; letter-spacing: .06em; margin: 10px 0 4px;}

/* Sol menü: aktif öğe mavi zeminli */
[class*="st-key-nav_"] button {justify-content: flex-start; border: 0; background: transparent;
    color: #2A3350; font-weight: 600; min-height: 42px;}
[class*="st-key-nav_"] button:hover {background: #F2F5FE; color: #2747D9;}
[class*="st-key-navon_"] button {justify-content: flex-start; border: 0; background: #EAEFFD;
    color: #2747D9; font-weight: 700; min-height: 42px;}

/* İngilizce alev kutusu */
.sp-eng {border-radius: 16px; padding: 14px; background: #FFF3EC; border: 1px solid #F8D9C8; margin-top: 14px;}
.sp-eng .t {font-size: 12px; font-weight: 700; color: #9A3412;}
.sp-eng .n {font-size: 24px; font-weight: 800; line-height: 1.1; color: #141A2B;}
.sp-week {display: flex; gap: 4px; margin-top: 10px;}
.sp-week div {flex: 1; height: 24px; border-radius: 6px; display: flex; align-items: center;
              justify-content: center; font-size: 11px; font-weight: 800;}
[class*="st-key-engbtn"] button {background: #F06A2A; border-color: #F06A2A; color: #FFFFFF; font-weight: 800;}
[class*="st-key-engbtn"] button:hover {background: #D85A1F; border-color: #D85A1F; color: #FFFFFF;}

.sp-h1 {font-size: 30px; font-weight: 800; letter-spacing: -0.02em; color: #141A2B; margin: 2px 0 6px;}
.sp-date {font-size: 13px; color: #5A6275;}
.sp-card {background: #FFFFFF; border: 1px solid #E2E6EF; border-radius: 16px; padding: 16px 18px; min-height: 96px;}
.sp-card .k {font-size: 12px; font-weight: 700; color: #2747D9;}
.sp-card .v {font-size: 16px; font-weight: 800; color: #141A2B; margin: 4px 0;}
.sp-small {font-size: 13px; color: #5A6275;}
.sp-muted {color: #5A6275; font-size: 13px;}
.sp-panel {font-size: 15px; font-weight: 800; color: #141A2B; margin-bottom: 2px;}
.sp-warn {font-size: 12px; color: #9A3412; background: #FFF3EC; border-radius: 8px; padding: 8px 10px;}
.sp-gen {display: inline-block; font-size: 12px; font-weight: 700; color: #9A3412; background: #FFF3EC;
         border-radius: 6px; padding: 1px 8px; margin: 6px 6px 0 0;}

.sp-class {display: flex; gap: 10px; padding: 9px 10px; border-radius: 12px; background: #F8F9FC; margin-bottom: 6px;}
.sp-class .bar {width: 4px; border-radius: 2px;}
.sp-class b {font-size: 14px; color: #141A2B;} .sp-class span {font-size: 12px; color: #5A6275;}
.sp-exam {display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 8px 0;
          border-bottom: 1px solid #F1F3F8;}
.sp-exam b {font-size: 14px; color: #141A2B;} .sp-exam span.s {font-size: 12px; color: #5A6275;}
.sp-chip {font-size: 12px; font-weight: 800; padding: 3px 9px; border-radius: 999px; white-space: nowrap;}
.sp-soon {background: #FDEBE2; color: #B4441A;} .sp-later {background: #EEF1F7; color: #5A6275;}

.sp-pill {display: inline-block; font-size: 13px; font-weight: 700; color: #2747D9; background: #EAEFFD;
          padding: 6px 10px; border-radius: 999px;}
.sp-q {font-size: 22px; font-weight: 700; line-height: 1.35; color: #141A2B; margin: 12px 0 4px;}
.sp-row {display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap;}
.sp-src {font-size: 12px; color: #5A6275;}
[class*="st-key-opts_"] button {min-height: 56px; justify-content: flex-start; text-align: left;
    border: 2px solid #E2E6EF; border-radius: 12px; background: #FFFFFF; color: #141A2B; font-weight: 500;}
[class*="st-key-opts_"] button:hover {border-color: #2747D9; background: #F2F5FE; color: #141A2B;}

.sp-point {padding: 12px 0; border-bottom: 1px solid #E2E6EF; color: #141A2B;}
.sp-tag {display: inline-block; font-size: 12px; color: #5A6275; border: 1px solid #D5DBE7;
         border-radius: 6px; padding: 1px 8px; margin: 6px 6px 0 0;}
.sp-extra {margin-top: 8px; padding: 10px 12px; background: #F2F5FE; border-radius: 10px; font-size: 14px; color: #2A3350;}
.sp-extra b {display: block; font-size: 12px; color: #2747D9; margin-bottom: 2px;}
.sp-ok {color: #166534; font-weight: 700;} .sp-bad {color: #B42318; font-weight: 700;}
.sp-user {margin-left: auto; max-width: 80%; background: #2747D9; color: #FFFFFF; padding: 10px 14px;
          border-radius: 16px 16px 4px 16px; font-size: 15px; width: fit-content;}
.sp-bot {max-width: 92%; font-size: 15px; line-height: 1.6; color: #141A2B; margin: 10px 0 18px;}
.sp-flash {min-height: 200px; display: flex; flex-direction: column; justify-content: center; align-items: center;
           text-align: center; padding: 28px; border-radius: 18px; border: 2px solid #E2E6EF; background: #FFFFFF;}
.sp-flash.back {background: #F2F5FE; border-color: #2747D9;}
.sp-flash .big {font-size: 24px; font-weight: 800; color: #141A2B;}
.sp-flash .txt {font-size: 17px; color: #2A3350; line-height: 1.5;}
.sp-planday {display: flex; gap: 14px; padding: 12px 0; border-bottom: 1px solid #E2E6EF;}
.sp-planday .d {flex: none; width: 92px; font-weight: 800; color: #141A2B;}
.sp-today {background: #F2F5FE; border-radius: 10px; padding: 12px 10px;}
</style>
"""


def course_color(index: int) -> str:
    """Programda ve takvimde derse özel renk."""
    return COURSE_COLORS[index % len(COURSE_COLORS)]


def src_tag(source) -> str:
    """Kaynak etiketi; kaynak yoksa genel bilgi uyarısı."""
    if source is None:
        return GENERAL_TAG
    return f'<span class="sp-tag">{html.escape(source.file)} · s. {source.page}</span>'


def flame_svg(lit: bool, size: int = 42) -> str:
    """Basit, el çizimi bir alev (emoji yerine)."""
    outer, inner = (FLAME, "#FFC48A") if lit else ("#C3C9D6", "#E3E7EF")
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 64 64" aria-hidden="true">'
        f'<path d="M32 4c4 12 18 18 18 34a18 18 0 0 1-36 0c0-9 5-14 8-18 1 6 4 9 7 10'
        f'-2-9 0-18 3-26z" fill="{outer}"/>'
        f'<path d="M32 30c2 6 9 9 9 17a9 9 0 0 1-18 0c0-5 3-8 5-10 1 3 2 4 3 5'
        f'-1-4 0-8 1-12z" fill="{inner}"/></svg>'
    )


def render_brand() -> None:
    """Logo yazısı."""
    st.markdown('<div class="sp-brand">Study<span>Pulse</span></div>', unsafe_allow_html=True)


def render_english_box(streak: Streak, today: date) -> None:
    """Sol panelin altındaki İngilizce alevi: seri ve haftanın günleri."""
    cells = []
    for day, done in streak.week:
        if done:
            style = f"background:{FLAME};color:#FFFFFF"
        elif day == today:
            style = f"background:#FFFFFF;color:#9A3412;box-shadow:inset 0 0 0 2px {FLAME}"
        elif day < today:
            style = "background:#F8E3D7;color:#B86B45"
        else:
            style = "background:#FFFFFF;color:#C9A894"
        cells.append(f'<div style="{style}">{"PSÇPCCP"[day.weekday()]}</div>')
    note = "bugün tamam" if streak.done_today else "bugün çözülmedi"
    st.markdown(
        f'<div class="sp-eng"><div style="display:flex;gap:12px;align-items:center">'
        f'{flame_svg(streak.lit)}<div><div class="t">İNGİLİZCE</div>'
        f'<div class="n">{streak.days} gün</div><div class="sp-small">{note}</div></div></div>'
        f'<div class="sp-week">{"".join(cells)}</div></div>',
        unsafe_allow_html=True,
    )


def render_class(name: str, color: str, time_text: str, room: str) -> None:
    """Ders programındaki bir ders saati."""
    st.markdown(
        f'<div class="sp-class"><div class="bar" style="background:{color}"></div><div>'
        f"<b>{html.escape(name)}</b><br><span>{html.escape(time_text)}"
        f'{" · " + html.escape(room) if room else ""}</span></div></div>',
        unsafe_allow_html=True,
    )


def render_exam(name: str, kind: str, exam_date: date, days_left: int) -> None:
    """Sınav takvimindeki bir sınav ve kalan gün."""
    chip = "sp-soon" if days_left <= 7 else "sp-later"
    left = "bugün" if days_left == 0 else f"{days_left} gün"
    st.markdown(
        f'<div class="sp-exam"><div><b>{html.escape(name)}</b><br>'
        f'<span class="s">{html.escape(kind)} · {exam_date:%d.%m.%Y}</span></div>'
        f'<span class="sp-chip {chip}">{left}</span></div>',
        unsafe_allow_html=True,
    )


def quiz_stepper(name: str, label: str, questions: list[QuizQuestion]) -> list[int] | None:
    """Soruları tek tek gösterir; şıkka tıklanınca sonraki soruya geçer.

    Bütün sorular cevaplanınca seçilen şıkların listesini döndürür, o zamana kadar None.
    """
    progress = st.session_state.setdefault(name, {"i": 0, "answers": []})
    i = progress["i"]
    if i >= len(questions):
        return list(progress["answers"])
    q = questions[i]
    with st.container(border=True):
        st.markdown(
            f'<div class="sp-row"><span class="sp-pill">{html.escape(label)} · {i + 1} / '
            f"{len(questions)}</span>{src_tag(q.source)}</div>"
            f'<div class="sp-q">{html.escape(q.question)}</div>',
            unsafe_allow_html=True,
        )
        with st.container(key=f"opts_{name}"):
            cols = st.columns(2)
            for j, option in enumerate(q.options):
                with cols[j % 2]:
                    if st.button(f"**{'ABCD'[j]}**  {option}", key=f"{name}-{i}-{j}", width="stretch"):
                        progress["answers"].append(j)
                        progress["i"] += 1
                        st.rerun()
        st.progress(i / len(questions))
    return None


def render_results(questions: list[QuizQuestion], choices: list[int | None]) -> int:
    """Doğru/yanlış, açıklama ve kaynak; doğru sayısını döndürür."""
    correct = 0
    for i, (q, chosen) in enumerate(zip(questions, choices), start=1):
        ok = chosen == q.correct_index
        correct += ok
        mark = '<span class="sp-ok">Doğru</span>' if ok else '<span class="sp-bad">Yanlış</span>'
        st.markdown(
            f'<div class="sp-point"><b>{i}. {html.escape(q.question)}</b><br>{mark} · '
            f"Doğru cevap: {html.escape(q.options[q.correct_index])}<br>"
            f'<span class="sp-muted">{html.escape(q.explanation)}</span><br>{src_tag(q.source)}</div>',
            unsafe_allow_html=True,
        )
    return correct


def render_summary(summary) -> None:
    """Kaynak etiketli özet maddeleri ve isteğe bağlı 'daha anlaşılır anlatım' kutuları."""
    st.markdown(f"#### {html.escape(summary.title)}")
    for point in summary.points:
        sources = "".join(src_tag(s) for s in point.sources)
        extra = (
            '<div class="sp-extra"><b>Daha anlaşılır anlatım · notlarda yok</b>'
            f"{html.escape(point.explanation)}</div>"
            if point.explanation
            else ""
        )
        st.markdown(
            f'<div class="sp-point">{html.escape(point.text)}<br>{sources}{extra}</div>',
            unsafe_allow_html=True,
        )


def render_chat(history: list[dict]) -> None:
    """Sohbet geçmişi: kullanıcı balonu, cevap ve kaynak/genel bilgi etiketi."""
    for turn in history:
        st.markdown(f'<div class="sp-user">{html.escape(turn["q"])}</div>', unsafe_allow_html=True)
        if turn.get("general"):
            tags = GENERAL_TAG
        else:
            tags = "".join(
                f'<span class="sp-tag">{html.escape(s["file"])} · s. {s["page"]}</span>'
                for s in turn.get("sources", [])
            )
        extra = (
            '<div class="sp-extra"><b>Daha anlaşılır anlatım</b>'
            f'{html.escape(turn["explanation"])}</div>'
            if turn.get("explanation")
            else ""
        )
        st.markdown(
            f'<div class="sp-bot">{html.escape(turn["a"])}<br>{tags}{extra}</div>',
            unsafe_allow_html=True,
        )


def render_flashcards(name: str, cards: list[dict]) -> None:
    """Kartları tek tek gösterir; çevir, önceki, sonraki."""
    state = st.session_state.setdefault(name, {"i": 0, "back": False})
    i = min(state["i"], len(cards) - 1)
    card = cards[i]
    if state["back"]:
        source = card.get("source")
        tag = (
            f'<span class="sp-tag">{html.escape(source["file"])} · s. {source["page"]}</span>'
            if source
            else GENERAL_TAG
        )
        body = f'<div class="sp-flash back"><div class="txt">{html.escape(card["back"])}</div>{tag}</div>'
    else:
        body = f'<div class="sp-flash"><div class="big">{html.escape(card["front"])}</div></div>'
    st.markdown(body, unsafe_allow_html=True)
    st.caption(f"Kart {i + 1} / {len(cards)}")
    prev_col, flip_col, next_col = st.columns(3)
    if prev_col.button("Önceki", key=f"{name}-prev", disabled=i == 0, width="stretch"):
        state.update(i=i - 1, back=False)
        st.rerun()
    if flip_col.button("Çevir", key=f"{name}-flip", type="primary", width="stretch"):
        state["back"] = not state["back"]
        st.rerun()
    if next_col.button("Sonraki", key=f"{name}-next", disabled=i >= len(cards) - 1, width="stretch"):
        state.update(i=i + 1, back=False)
        st.rerun()


def render_plan(days: list[dict], today: date) -> None:
    """Gün gün çalışma planı; bugün vurgulanır."""
    for d in days:
        day = date.fromisoformat(d["day"])
        if d["topics"]:
            text = " · ".join(
                f'{html.escape(t["name"])} <span class="sp-tag">{html.escape(t["file"])} · s. '
                f'{", ".join(str(p) for p in t["pages"][:6])}</span>'
                for t in d["topics"]
            )
        else:
            text = "Genel tekrar: yanlış yaptığın soruları ve bilgi kartlarını gözden geçir."
        css = "sp-planday sp-today" if day == today else "sp-planday"
        st.markdown(
            f'<div class="{css}"><div class="d">{day:%d.%m}{" · bugün" if day == today else ""}'
            f"</div><div>{text}</div></div>",
            unsafe_allow_html=True,
        )
