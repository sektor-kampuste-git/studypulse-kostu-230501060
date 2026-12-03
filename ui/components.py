"""Tekrar kullanılan arayüz parçaları ("Kampüs" tasarımı). İş mantığı içermez; yalnızca çizer.

Model veya kullanıcıdan gelen her metin HTML'e konmadan önce ``html.escape`` ile kaçışlanır.
"""

from __future__ import annotations

import html
from datetime import date, timedelta

import streamlit as st

from studypulse.features.daily import FlameState, FlameStatus
from studypulse.schemas import QuizQuestion

BLUE, FLAME, INK, MUTED, LINE = "#2747D9", "#F06A2A", "#141A2B", "#5A6275", "#E2E6EF"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap');
.stApp, .stApp p, .stApp label, .stApp button, .stApp input, .stApp textarea,
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp li,
.stApp [data-testid="stMarkdownContainer"] {font-family: 'Manrope', sans-serif;}
.block-container {max-width: 1120px; padding-top: 1.2rem;}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] {display: none;}

.sp-brand {font-size: 22px; font-weight: 800; letter-spacing: -0.02em; color: #141A2B; padding-top: 6px;}
.sp-brand span {color: #2747D9;}

.stTabs [data-baseweb="tab-list"] {gap: 8px; border-bottom: 1px solid #E2E6EF;}
.stTabs [data-baseweb="tab"] {height: 52px; font-weight: 600; font-size: 15px; color: #5A6275;}
.stTabs [aria-selected="true"] {color: #141A2B;}

.sp-card {background: #FFFFFF; border: 1px solid #E2E6EF; border-radius: 14px; padding: 18px 22px;}
.sp-stats {display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px;}
@media (max-width: 700px) {.sp-stats {grid-template-columns: 1fr;}}
.sp-stat {display: flex; gap: 14px; align-items: center;}
.sp-big {font-size: 30px; font-weight: 800; line-height: 1; color: #141A2B;}
.sp-small {font-size: 13px; color: #5A6275; margin-top: 4px;}
.sp-days {display: grid; grid-template-columns: repeat(auto-fit, minmax(30px, 1fr)); gap: 6px; margin: 16px 0 6px;}
.sp-day {height: 34px; border-radius: 8px; display: flex; align-items: center; justify-content: center;
         font-size: 12px; font-weight: 700;}
.sp-pill {display: inline-block; font-size: 13px; font-weight: 700; color: #2747D9; background: #EAEFFD;
          padding: 6px 10px; border-radius: 999px;}
.sp-q {font-size: 23px; font-weight: 700; line-height: 1.35; letter-spacing: -0.01em; color: #141A2B; margin: 12px 0 4px;}
.sp-src {display: inline-block; font-size: 12px; color: #5A6275;}
.sp-row {display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap;}

[class*="st-key-opts_"] button {min-height: 56px; justify-content: flex-start; text-align: left;
    border: 2px solid #E2E6EF; border-radius: 12px; background: #FFFFFF; color: #141A2B; font-weight: 500;}
[class*="st-key-opts_"] button:hover {border-color: #2747D9; background: #F2F5FE; color: #141A2B;}
[class*="st-key-opts_"] button p {font-size: 15px;}

.sp-point {padding: 12px 0; border-bottom: 1px solid #E2E6EF; color: #141A2B;}
.sp-tag {display: inline-block; font-size: 12px; color: #5A6275; border: 1px solid #D5DBE7;
         border-radius: 6px; padding: 1px 8px; margin: 6px 6px 0 0;}
.sp-extra {margin-top: 8px; padding: 10px 12px; background: #F2F5FE; border-radius: 10px; font-size: 14px; color: #2A3350;}
.sp-extra b {display: block; font-size: 12px; color: #2747D9; margin-bottom: 2px;}
.sp-muted {color: #5A6275; font-size: 13px;}
.sp-ok {color: #166534; font-weight: 700;} .sp-bad {color: #B42318; font-weight: 700;}
</style>
"""

STATE_TEXT = {
    FlameState.NOT_STARTED: "takvim henüz başlamadı",
    FlameState.BURNING: "bugünün testi tamam",
    FlameState.WAITING: "bugün henüz çözülmedi",
    FlameState.OUT: "bir gün kaçtı, alev söndü",
    FlameState.FINISHED: "sınav günü geldi",
}


def flame_svg(lit: bool, size: int = 48) -> str:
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
    """Sol üstteki logo yazısı."""
    st.markdown('<div class="sp-brand">Study<span>Pulse</span></div>', unsafe_allow_html=True)


def render_today_header(
    status: FlameStatus,
    start: date,
    exam: date,
    done_days: set[date],
    today: date,
    accuracy: int | None,
) -> None:
    """Üç istatistik kartı (seri, kalan gün, doğru oranı) ve numaralı gün şeridi."""
    lit = status.state is FlameState.BURNING or (
        status.state is FlameState.WAITING and status.streak > 0
    )
    acc = f"%{accuracy}" if accuracy is not None else "—"
    cells = []
    for i in range(status.total_days):
        day = start + timedelta(days=i)
        if day in done_days:
            style = f"background:{FLAME};color:#FFFFFF"
        elif day == today:
            style = f"background:#FFFFFF;color:{INK};box-shadow:inset 0 0 0 2px {FLAME}"
        elif day < today:
            style = "background:#F6E3DB;color:#9A3412"
        else:
            style = f"background:#E8ECF4;color:{MUTED}"
        cells.append(f'<div class="sp-day" title="{day:%d.%m}" style="{style}">{i + 1}</div>')
    st.markdown(
        f"""<div class="sp-stats">
  <div class="sp-card sp-stat">{flame_svg(lit)}<div><div class="sp-big">{status.streak} gün</div>
    <div class="sp-small">Seri · {STATE_TEXT[status.state]}</div></div></div>
  <div class="sp-card"><div class="sp-big">{max(status.days_left, 0)}</div>
    <div class="sp-small">gün kaldı · sınav {exam:%d.%m.%Y}</div></div>
  <div class="sp-card"><div class="sp-big">{acc}</div>
    <div class="sp-small">son testlerde doğru oranı</div></div>
</div><div class="sp-days">{"".join(cells)}</div>""",
        unsafe_allow_html=True,
    )


def quiz_stepper(name: str, label: str, questions: list[QuizQuestion]) -> list[int] | None:
    """Soruları tek tek gösterir; şıkka tıklanınca sonraki soruya geçer.

    Bütün sorular cevaplanınca seçilen şıkların listesini döndürür, o zamana kadar None.
    İlerleme ``st.session_state[name]`` içinde tutulur.
    """
    progress = st.session_state.setdefault(name, {"i": 0, "answers": []})
    i = progress["i"]
    if i >= len(questions):
        return list(progress["answers"])

    q = questions[i]
    with st.container(border=True):
        st.markdown(
            f'<div class="sp-row"><span class="sp-pill">{html.escape(label)} · {i + 1} / '
            f'{len(questions)}</span><span class="sp-src">Kaynak: {html.escape(q.source.file)} · '
            f's. {q.source.page}</span></div><div class="sp-q">{html.escape(q.question)}</div>',
            unsafe_allow_html=True,
        )
        with st.container(key=f"opts_{name}"):
            cols = st.columns(2)
            for j, option in enumerate(q.options):
                with cols[j % 2]:
                    if st.button(
                        f"**{'ABCD'[j]}**  {option}", key=f"{name}-{i}-{j}", width="stretch"
                    ):
                        progress["answers"].append(j)
                        progress["i"] += 1
                        st.rerun()
        st.progress(i / len(questions))
    return None


def render_results(questions: list[QuizQuestion], choices: list[int | None]) -> int:
    """Doğru/yanlış, açıklama ve kaynak sayfayı gösterir; doğru sayısını döndürür."""
    correct = 0
    for i, (q, chosen) in enumerate(zip(questions, choices), start=1):
        ok = chosen == q.correct_index
        correct += ok
        mark = '<span class="sp-ok">Doğru</span>' if ok else '<span class="sp-bad">Yanlış</span>'
        st.markdown(
            f'<div class="sp-point"><b>{i}. {html.escape(q.question)}</b><br>{mark} · '
            f"Doğru cevap: {html.escape(q.options[q.correct_index])}<br>"
            f'<span class="sp-muted">{html.escape(q.explanation)}</span><br>'
            f'<span class="sp-tag">{html.escape(q.source.file)} · s. {q.source.page}</span></div>',
            unsafe_allow_html=True,
        )
    return correct
