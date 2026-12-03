"""Tekrar kullanılan arayüz parçaları. İş mantığı içermez; yalnızca çizer."""

from __future__ import annotations

import html
from datetime import date, timedelta

import streamlit as st

from studypulse.features.daily import FlameState, FlameStatus
from studypulse.schemas import QuizQuestion

ACCENT, MUTED, LINE = "#C2410C", "#B9AFA3", "#E7E0D6"

CSS = """
<style>
  .block-container {max-width: 1100px; padding-top: 2.2rem;}
  .sp-point {padding: .65rem 0; border-bottom: 1px solid #E7E0D6;}
  .sp-src {display:inline-block; margin-top:.3rem; padding:.05rem .5rem;
           border:1px solid #D6CCBE; border-radius:3px; font-size:.78rem;
           color:#6B5E4F; font-family: ui-monospace, monospace;}
  .sp-muted {color:#7A7068; font-size:.85rem;}
  .sp-extra {margin-top:.5rem; padding:.45rem .7rem; background:#F0EBE3;
             border-left:3px solid #C2410C; font-size:.92rem; color:#3F3A35;}
  .sp-tag {font-size:.72rem; letter-spacing:.03em; text-transform:uppercase; color:#9A4A1E;}
  .sp-flame {display:flex; gap:1.1rem; align-items:center;}
  .sp-streak {font-size:2.6rem; line-height:1; font-weight:600; color:#1F2937;}
  .sp-days {display:flex; gap:4px; flex-wrap:wrap; margin-top:.6rem;}
  .sp-day {width:18px; height:18px; border-radius:3px; border:1px solid #E7E0D6;}
  .sp-ok {color:#166534;} .sp-bad {color:#9A3412;}
</style>
"""

STATE_TEXT = {
    FlameState.NOT_STARTED: "Takvim henüz başlamadı.",
    FlameState.BURNING: "Bugünün testi tamam. Alev yanıyor.",
    FlameState.WAITING: "Alevin bugün sönmemesi için günlük testi çöz.",
    FlameState.OUT: "Bir gün kaçtı, alev söndü. Bugün çözersen yeniden yanar.",
    FlameState.FINISHED: "Sınav günü geldi. Başarılar!",
}


def flame_svg(lit: bool, size: int = 64) -> str:
    """Basit, el çizimi bir alev (emoji yerine)."""
    outer, inner = (ACCENT, "#F59E0B") if lit else (MUTED, "#D6CCBE")
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 64 64" aria-hidden="true">'
        f'<path d="M32 4c4 12 18 18 18 34a18 18 0 0 1-36 0c0-9 5-14 8-18 1 6 4 9 7 10'
        f'-2-9 0-18 3-26z" fill="{outer}"/>'
        f'<path d="M32 30c2 6 9 9 9 17a9 9 0 0 1-18 0c0-5 3-8 5-10 1 3 2 4 3 5'
        f'-1-4 0-8 1-12z" fill="{inner}"/></svg>'
    )


def render_flame(status: FlameStatus, start: date, done_days: set[date], today: date) -> None:
    """Alev, seri sayısı ve sınava kadar her günü gösteren şerit."""
    lit = status.state is FlameState.BURNING or (
        status.state is FlameState.WAITING and status.streak > 0
    )
    cells = []
    for i in range(status.total_days):
        day = start + timedelta(days=i)
        color = ACCENT if day in done_days else ("#FFFFFF" if day >= today else "#EDE6DC")
        ring = f"box-shadow:0 0 0 2px {ACCENT}55;" if day == today else ""
        cells.append(
            f'<div class="sp-day" title="{day:%d.%m}" style="background:{color};{ring}"></div>'
        )
    st.markdown(
        f'<div class="sp-flame">{flame_svg(lit)}<div>'
        f'<div class="sp-streak">{status.streak} gün</div>'
        f'<div class="sp-muted">{html.escape(STATE_TEXT[status.state])}<br>'
        f"Sınava {max(status.days_left, 0)} gün · {status.completed_days}/{status.total_days} "
        f'gün tamamlandı</div></div></div><div class="sp-days">{"".join(cells)}</div>',
        unsafe_allow_html=True,
    )


def render_question_form(key: str, questions: list[QuizQuestion]) -> list[int | None] | None:
    """Soruları form olarak çizer; gönderilince seçilen şıkların listesini döndürür."""
    with st.form(key):
        choices: list[int | None] = []
        for i, q in enumerate(questions, start=1):
            st.markdown(f"**{i}. {html.escape(q.question)}**")
            choices.append(
                st.radio(
                    f"Soru {i}",
                    options=list(range(4)),
                    format_func=lambda j, q=q: f"{'ABCD'[j]}) {q.options[j]}",
                    index=None,
                    key=f"{key}-{i}",
                    label_visibility="collapsed",
                )
            )
        submitted = st.form_submit_button("Testi bitir", type="primary")
    return choices if submitted else None


def render_results(questions: list[QuizQuestion], choices: list[int | None]) -> int:
    """Doğru/yanlış, açıklama ve kaynak sayfayı gösterir; doğru sayısını döndürür."""
    correct = 0
    for i, (q, chosen) in enumerate(zip(questions, choices), start=1):
        ok = chosen == q.correct_index
        correct += ok
        mark = '<span class="sp-ok">Doğru</span>' if ok else '<span class="sp-bad">Yanlış</span>'
        answer = html.escape(q.options[q.correct_index])
        st.markdown(
            f'<div class="sp-point"><b>{i}.</b> {mark} · Doğru cevap: {answer}<br>'
            f'<span class="sp-muted">{html.escape(q.explanation)}</span><br>'
            f'<span class="sp-src">{html.escape(q.source.file)} · s. {q.source.page}</span></div>',
            unsafe_allow_html=True,
        )
    return correct
