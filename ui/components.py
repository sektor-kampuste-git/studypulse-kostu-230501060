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
GENERAL_TAG = '<span class="sp-gen">Model bilgisi · kontrol et</span>'
GENERAL_BANNER = ('<div class="sp-warn">Bu içerik bir belgeye değil, modelin genel bilgisine dayanır; '
                  "önemli bilgileri ders kaynağınla karşılaştır.</div>")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap');
.stApp, .stApp p, .stApp label, .stApp button, .stApp input, .stApp textarea,
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp li,
.stApp [data-testid="stMarkdownContainer"] {font-family: 'Manrope', sans-serif;}
.block-container {max-width: 1320px; padding-top: 1.6rem;}
/* Tıklamadan sonra sayfa yeniden çizilirken içerik soluklaşmasın */
[data-stale="true"], .stale-element, [data-testid="stElementContainer"][data-stale] {
    opacity: 1 !important; transition: none !important;}
[data-testid="stSidebar"] {background: #FFFFFF; border-right: 1px solid #E2E6EF;}
[data-testid="stSidebar"] .block-container, [data-testid="stSidebarUserContent"] {padding-top: 1rem;}

.sp-brand {font-size: 22px; font-weight: 800; letter-spacing: -0.02em; color: #141A2B; padding: 4px 0 8px;}
.sp-brand span {color: #2747D9;}
.sp-label {font-size: 11px; font-weight: 700; color: #5A6275; letter-spacing: .06em; margin: 10px 0 4px;}

/* Sol menü: aktif öğe mavi zeminli */
[class*="st-key-nav_"] button {justify-content: flex-start; border: 0; background: transparent;
    color: #2A3350; font-weight: 600; min-height: 42px;}
[class*="st-key-nav_"] button:hover {background: #F2F5FE; color: #2747D9;}
/* Materyallerim listesi: tek satır, sola yaslı, sığmayan başlık "…" ile kısalır */
[class*="st-key-nav_mat"] button {min-height: 34px; padding: 4px 8px;}
[class*="st-key-nav_mat"] button p {font-size: 13px; font-weight: 500; text-align: left;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%;}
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
.sp-gen {display: inline-block; font-size: 12px; font-weight: 600; color: #9A3412; background: #FFF8F3;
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
.sp-topic {padding: 8px 0;}
.sp-topic .n {display: flex; justify-content: space-between; gap: 10px; font-size: 14px;}
.sp-topic .n span {color: #5A6275; font-size: 13px; white-space: nowrap;}
.sp-topic .bar {height: 8px; border-radius: 4px; background: #EEF1F7; margin-top: 5px; overflow: hidden;}
.sp-topic .bar div {height: 100%; border-radius: 4px;}
</style>
"""


def course_color(index: int) -> str:
    """Programda ve takvimde derse özel renk."""
    return COURSE_COLORS[index % len(COURSE_COLORS)]


def src_tag(source, all_general: bool = False) -> str:
    """Kaynak etiketi; kaynak yoksa genel bilgi uyarısı.

    ``all_general``: çıktının tamamı belgesiz (genel bilgi) üretildiyse her öğeye etiket konmaz;
    bunun yerine çıktının üstünde tek bir uyarı gösterilir (``GENERAL_BANNER``).
    """
    if source is None:
        return "" if all_general else GENERAL_TAG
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


def quiz_stepper(
    name: str, label: str, questions: list[QuizQuestion], *, scope: str = "app"
) -> list[int] | None:
    """Soruları tek tek gösterir; şıkka tıklanınca sonraki soruya geçer.

    Bütün sorular cevaplanınca seçilen şıkların listesini döndürür, o zamana kadar None.
    Pencere (dialog) içinde ``scope="fragment"`` verilir ki pencere kapanmasın.
    """
    progress = st.session_state.setdefault(name, {"i": 0, "answers": []})
    i = progress["i"]
    if i >= len(questions):
        return list(progress["answers"])
    q = questions[i]
    with st.container(border=True):
        st.markdown(
            f'<div class="sp-row"><span class="sp-pill">{html.escape(label)} · {i + 1} / '
            f"{len(questions)}</span>{src_tag(q.source, all(x.source is None for x in questions))}</div>"
            f'<div class="sp-q">{html.escape(q.question)}</div>',
            unsafe_allow_html=True,
        )
        with st.container(key=f"opts_{name}"):
            # Pencerede şıklar NotebookLM'deki gibi alt alta; sayfada iki sütun
            cols = st.columns(1 if scope == "fragment" else 2)
            for j, option in enumerate(q.options):
                with cols[j % len(cols)]:
                    if st.button(f"**{'ABCD'[j]}**  {option}", key=f"{name}-{i}-{j}", width="stretch"):
                        progress["answers"].append(j)
                        progress["i"] += 1
                        st.rerun(scope=scope)
        bar, back = st.columns([5, 1], vertical_alignment="center")
        bar.progress(i / len(questions))
        if i > 0 and back.button("Önceki", key=f"{name}-back-{i}"):
            progress["answers"].pop()
            progress["i"] -= 1
            st.rerun(scope=scope)
    return None


def render_results(questions: list[QuizQuestion], choices: list[int | None]) -> int:
    """Doğru/yanlış, açıklama ve kaynak; doğru sayısını döndürür."""
    correct = 0
    all_general = all(q.source is None for q in questions)
    for i, (q, chosen) in enumerate(zip(questions, choices), start=1):
        ok = chosen == q.correct_index
        correct += ok
        mark = '<span class="sp-ok">Doğru</span>' if ok else '<span class="sp-bad">Yanlış</span>'
        st.markdown(
            f'<div class="sp-point"><b>{i}. {html.escape(q.question)}</b><br>{mark} · '
            f"Doğru cevap: {html.escape(q.options[q.correct_index])}<br>"
            f'<span class="sp-muted">{html.escape(q.explanation)}</span><br>{src_tag(q.source, all_general)}'
            + (f'<span class="sp-gen">Şüpheli soru · {html.escape(q.flag)}</span>' if q.flag else "")
            + "</div>",
            unsafe_allow_html=True,
        )
    return correct


def render_summary(summary) -> None:
    """Tek, akıcı özet: başlık, Markdown metin, en altta kaynak sayfalar.

    Metin ``st.markdown`` ile HTML'e izin verilmeden basılır (model HTML yazsa da çalışmaz).
    """
    st.markdown(f"### {summary.title}")
    st.markdown(summary.body)
    by_file: dict[str, list[int]] = {}
    for s in summary.sources:
        by_file.setdefault(s.file, []).append(s.page)
    pages = " · ".join(
        f"{html.escape(f)}: s. {', '.join(str(p) for p in sorted(set(ps)))}" for f, ps in by_file.items()
    )
    st.markdown(
        f'<p class="sp-muted" style="margin-top:14px">Kaynak sayfalar: {pages} · '
        "Yapay zekâ belgeyi kendi bilgisiyle harmanlayarak yazdı; önemli bilgileri notunla karşılaştır.</p>",
        unsafe_allow_html=True,
    )


def legacy_summary_markdown(payload: dict) -> str:
    """Eski (madde + etiket) biçimde kaydedilmiş özetleri düz Markdown'a çevirir."""
    lines = [f"### {payload.get('title', 'Özet')}"]
    lines += [f"- {p['text']}" for p in payload.get("points", [])]
    return "\n".join(lines)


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
            f'<div class="sp-bot">{html.escape(turn["a"])}<br>{tags}{extra}'
            + (f'<div class="sp-src">{html.escape(turn["meta"])}</div>' if turn.get("meta") else "")
            + "</div>",
            unsafe_allow_html=True,
        )


FLASHCARD_HTML = """<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;800&display=swap" rel="stylesheet">
<style>
body{margin:0;font-family:Manrope,sans-serif;color:#141A2B}
.scene{perspective:1200px;height:230px;cursor:pointer}
.card{position:relative;width:100%;height:100%;transition:transform .45s;transform-style:preserve-3d}
.card.flip{transform:rotateY(180deg)}
.face{position:absolute;inset:0;backface-visibility:hidden;border-radius:18px;display:flex;flex-direction:column;
 align-items:center;justify-content:center;text-align:center;padding:24px;box-sizing:border-box}
.front{background:#fff;border:2px solid #E2E6EF;font-size:24px;font-weight:800}
.back{background:#F2F5FE;border:2px solid #2747D9;transform:rotateY(180deg);font-size:17px;line-height:1.5;color:#2A3350}
.tag{margin-top:12px;font-size:12px;padding:2px 9px;border-radius:6px;border:1px solid #D5DBE7;color:#5A6275}
.gen{border:0;background:#FFF3EC;color:#9A3412;font-weight:700}
.bar{display:flex;gap:8px;margin-top:12px;align-items:center}
button{flex:1;font:inherit;font-weight:700;min-height:44px;border-radius:10px;border:1px solid #D5DBE7;background:#fff;color:#141A2B;cursor:pointer}
button.primary{background:#2747D9;border-color:#2747D9;color:#fff}
button:disabled{opacity:.4;cursor:default}
.count{font-size:13px;color:#5A6275;min-width:70px;text-align:center}
</style></head><body>
<div class="scene" id="scene" title="Çevirmek için tıkla"><div class="card" id="card">
<div class="face front" id="front"></div><div class="face back"><div id="back"></div><span class="tag" id="tag"></span></div>
</div></div>
<div class="bar"><button id="prev">Önceki</button><button class="primary" id="flip">Çevir</button>
<span class="count" id="count"></span><button id="next">Sonraki</button></div>
<script>
const cards = __CARDS__; let i = 0;
const allGeneral = cards.every((c) => !c.source);
const $ = (id) => document.getElementById(id);
function show() {
  const c = cards[i]; $("card").classList.remove("flip");
  $("front").textContent = c.front; $("back").textContent = c.back;
  const tag = $("tag");
  if (c.source) { tag.textContent = c.source.file + " · s. " + c.source.page; tag.className = "tag"; }
  else if (allGeneral) { tag.textContent = ""; tag.className = ""; }
  else { tag.textContent = "Model bilgisi · kontrol et"; tag.className = "tag gen"; }
  $("count").textContent = (i + 1) + " / " + cards.length;
  $("prev").disabled = i === 0; $("next").disabled = i === cards.length - 1;
}
const flip = () => $("card").classList.toggle("flip");
$("scene").onclick = flip; $("flip").onclick = flip;
$("prev").onclick = () => { if (i > 0) { i--; show(); } };
$("next").onclick = () => { if (i < cards.length - 1) { i++; show(); } };
show();
</script></body></html>"""


def render_flashcards(cards: list[dict]) -> None:
    """Kartları tarayıcı içinde çizer: çevirme ve ileri/geri sunucuya gitmeden, anında çalışır.

    Metinler JavaScript'te ``textContent`` ile basılır (HTML olarak yorumlanmaz).
    """
    import json

    import streamlit.components.v1 as components

    data = json.dumps(
        [{"front": c["front"], "back": c["back"], "source": c.get("source")} for c in cards],
        ensure_ascii=True,
    ).replace("</", "<\\/")
    components.html(FLASHCARD_HTML.replace("__CARDS__", data), height=310)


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


def _js_data(value) -> str:
    """Python verisini <script> içine güvenle gömülecek JSON'a çevirir (``</`` kaçışlanır)."""
    import json

    return json.dumps(value, ensure_ascii=True).replace("</", "<\\/")


CORNELL_HTML = """<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;800&display=swap" rel="stylesheet">
<style>
body{margin:0;font-family:Manrope,sans-serif;color:#141A2B}
.bar{display:flex;gap:8px;align-items:center;margin-bottom:10px}
.bar span{font-size:13px;color:#5A6275}
button{font:inherit;font-weight:700;min-height:38px;padding:0 14px;border-radius:10px;border:1px solid #D5DBE7;
 background:#fff;color:#141A2B;cursor:pointer}
button.on{background:#2747D9;border-color:#2747D9;color:#fff}
.page{border:1px solid #E2E6EF;border-radius:14px;overflow:hidden;background:#fff}
.row{display:grid;grid-template-columns:30% 70%;border-bottom:1px solid #E2E6EF}
.cue{padding:12px 14px;font-weight:800;font-size:15px;border-right:2px solid #2747D9;background:#F8F9FC}
.note{padding:12px 14px;font-size:15px;line-height:1.55;color:#2A3350;cursor:default}
.head .cue,.head .note{font-size:11px;letter-spacing:.06em;color:#2747D9;font-weight:800;padding:8px 14px}
.tag{display:inline-block;margin-top:6px;font-size:12px;padding:1px 8px;border-radius:6px;border:1px solid #D5DBE7;color:#5A6275}
.gen{border:0;background:#FFF3EC;color:#9A3412;font-weight:700}
.hide .note.closed{color:transparent;background:repeating-linear-gradient(90deg,#EEF1F7 0 12px,#F5F7FB 12px 24px);cursor:pointer}
.hide .note.closed .tag{visibility:hidden}
.sum{padding:12px 14px;border-top:2px solid #2747D9}
.sum b{display:block;font-size:11px;letter-spacing:.06em;color:#2747D9;margin-bottom:4px}
.sum div{font-size:15px;line-height:1.55}
</style></head><body>
<div class="bar"><button id="toggle">Notları gizle (kendini test et)</button><span id="hint"></span></div>
<div class="page" id="page">
 <div class="row head"><div class="cue">İPUÇLARI / SORULAR</div><div class="note">NOTLAR</div></div>
 <div id="rows"></div>
 <div class="sum"><b>ÖZET</b><div id="sum"></div></div>
</div>
<script>
const data = __DATA__;
const $ = (id) => document.getElementById(id);
data.rows.forEach((r) => {
  const row = document.createElement("div"); row.className = "row";
  const cue = document.createElement("div"); cue.className = "cue"; cue.textContent = r.cue;
  const note = document.createElement("div"); note.className = "note closed";
  const text = document.createElement("div"); text.textContent = r.note;
  const tag = document.createElement("span");
  if (r.source) { tag.className = "tag"; tag.textContent = r.source.file + " · s. " + r.source.page; }
  else if (!data.rows.every((x) => !x.source)) { tag.className = "tag gen"; tag.textContent = "Model bilgisi · kontrol et"; }
  note.append(text, tag);
  note.onclick = () => note.classList.remove("closed");
  row.append(cue, note); $("rows").append(row);
});
$("sum").textContent = data.summary;
$("toggle").onclick = () => {
  const hidden = $("page").classList.toggle("hide");
  document.querySelectorAll(".note").forEach((n) => n.classList.add("closed"));
  $("toggle").classList.toggle("on", hidden);
  $("toggle").textContent = hidden ? "Notları göster" : "Notları gizle (kendini test et)";
  $("hint").textContent = hidden ? "Soruyu cevapla, sonra notu görmek için gri alana tıkla." : "";
};
</script></body></html>"""


def render_cornell(note: dict) -> None:
    """Cornell sayfası: solda ipuçları, sağda notlar, altta özet.

    "Notları gizle" ile sağ sütun kapanır; öğrenci soruyu cevaplayıp tıklayınca o not açılır.
    Etkileşim tarayıcıda çalışır, sunucuya gitmez.
    """
    import streamlit.components.v1 as components

    height = 150 + sum(70 + 22 * (len(r["note"]) // 90) for r in note["rows"]) + 24 * (len(note["summary"]) // 90)
    components.html(CORNELL_HTML.replace("__DATA__", _js_data(note)), height=min(height, 1400), scrolling=True)


MINDMAP_HTML = """<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;800&display=swap" rel="stylesheet">
<style>
body{margin:0;font-family:Manrope,sans-serif;color:#141A2B;overflow:hidden}
#wrap{transform-origin:top left}
#map{position:relative;display:flex;align-items:center;gap:36px;padding:10px 4px;width:1100px}
svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:visible}
.side{flex:1;display:flex;flex-direction:column;gap:14px;position:relative;z-index:1}
.group{display:flex;align-items:center;gap:30px}
.left .group{flex-direction:row-reverse}
.center{flex:none;max-width:150px;padding:14px 16px;border-radius:16px;background:#141A2B;color:#fff;
 font-weight:800;font-size:16px;text-align:center;position:relative;z-index:1}
.branch{flex:none;width:130px;padding:8px 10px;border-radius:12px;color:#fff;font-weight:800;font-size:13.5px;text-align:center}
.kids{display:flex;flex-direction:column;gap:5px;flex:1}
.kid{padding:5px 9px;border-radius:9px;background:#F8F9FC;border:1px solid #E2E6EF;font-size:12.5px;line-height:1.35}
.left .kid{text-align:right}
.src{display:block;font-size:10.5px;font-weight:600;opacity:.85;margin-top:2px}
</style></head><body>
<div id="wrap"><div id="map"><svg id="lines"></svg><div class="side left" id="L"></div>
<div class="center" id="C"></div><div class="side right" id="R"></div></div></div>
<script>
const data = __DATA__;
const colors = ["#2747D9","#B4441A","#166534","#6B21A8","#8A5A00","#0F766E","#B42318"];
const $ = (id) => document.getElementById(id);
$("C").textContent = data.center;
const half = Math.ceil(data.branches.length / 2);
const links = [];
data.branches.forEach((b, i) => {
  const color = colors[i % colors.length];
  const group = document.createElement("div"); group.className = "group";
  const branch = document.createElement("div"); branch.className = "branch"; branch.style.background = color;
  branch.textContent = b.name;
  const src = document.createElement("span"); src.className = "src";
  const allGeneral = data.branches.every((x) => !x.source);
  src.textContent = b.source ? ("s. " + b.source.page) : (allGeneral ? "" : "model bilgisi");
  branch.append(src);
  const kids = document.createElement("div"); kids.className = "kids";
  b.children.forEach((c) => {
    const kid = document.createElement("div"); kid.className = "kid"; kid.textContent = c;
    kid.style[i < half ? "borderLeft" : "borderRight"] = "3px solid " + color;
    kids.append(kid); links.push([branch, kid, color, 1.6]);
  });
  group.append(branch, kids);
  (i < half ? $("R") : $("L")).append(group);
  links.push([$("C"), branch, color, 3]);
});
function fit() {
  // Harita sabit genişlikte (1100 px) çizilir, sonra pencereye sığacak kadar küçültülür:
  // kaydırmadan tamamı görünür.
  const map = $("map"), wrap = $("wrap");
  const scale = Math.min(1, window.innerWidth / map.offsetWidth, window.innerHeight / map.offsetHeight);
  wrap.style.transform = "scale(" + scale + ")";
}
function draw() {
  fit();
  const box = $("map").getBoundingClientRect(), svg = $("lines");
  const scale = box.width / $("map").offsetWidth;
  svg.innerHTML = "";
  links.forEach(([a, b, color, w]) => {
    const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
    const right = rb.left > ra.left;
    // ölçeklenmiş ekran koordinatlarını haritanın kendi (ölçeksiz) koordinatlarına çevir
    const x1 = ((right ? ra.right : ra.left) - box.left) / scale, y1 = (ra.top + ra.height / 2 - box.top) / scale;
    const x2 = ((right ? rb.left : rb.right) - box.left) / scale, y2 = (rb.top + rb.height / 2 - box.top) / scale;
    const mx = (x1 + x2) / 2;
    const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
    p.setAttribute("d", `M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}`);
    p.setAttribute("fill", "none"); p.setAttribute("stroke", color); p.setAttribute("stroke-width", w);
    p.setAttribute("stroke-linecap", "round");
    svg.append(p);
  });
}
draw(); window.addEventListener("resize", draw); document.fonts && document.fonts.ready.then(draw);
</script></body></html>"""


def render_mind_map(mind_map: dict, height: int = 560) -> None:
    """Zihin haritası: merkez ortada, dallar iki yana, kavramlar dalların ucunda.

    Yerleşim CSS ile yapılır, bağlantı eğrileri tarayıcıda kutuların konumuna göre çizilir;
    harita alana sığacak kadar küçültülür, böylece kaydırmadan tamamı görünür.
    """
    import streamlit.components.v1 as components

    components.html(MINDMAP_HTML.replace("__DATA__", _js_data(mind_map)), height=height)


POMODORO_HTML = """<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;800&display=swap" rel="stylesheet">
<style>
body{margin:0;font-family:Manrope,sans-serif;color:#141A2B}
.box{border:1px solid #E2E6EF;border-radius:14px;padding:10px 12px;background:#fff}
.top{display:flex;justify-content:space-between;align-items:baseline}
.t{font-size:11px;font-weight:800;letter-spacing:.06em;color:#5A6275}
.done{font-size:12px;color:#5A6275}
.time{font-size:30px;font-weight:800;letter-spacing:-.02em;margin:2px 0 8px}
.brk .time{color:#166534}
.row{display:flex;gap:6px}
button{flex:1;font:inherit;font-weight:700;font-size:13px;min-height:34px;border-radius:9px;border:1px solid #D5DBE7;
 background:#fff;color:#141A2B;cursor:pointer}
button.go{background:#2747D9;border-color:#2747D9;color:#fff}
</style></head><body>
<div class="box" id="box"><div class="top"><span class="t" id="mode">ODAK · 25 DK</span>
<span class="done" id="done"></span></div>
<div class="time" id="time">25:00</div>
<div class="row"><button class="go" id="start">Başla</button><button id="reset">Sıfırla</button>
<button id="skip">Mola</button></div></div>
<script>
// Durum tarayıcıda saklanır; sayfa yeniden çizilse de sayaç kaldığı yerden devam eder.
const FOCUS = 25 * 60, SHORT = 5 * 60, LONG = 15 * 60;
const $ = (id) => document.getElementById(id);
const store = { get() { try { return JSON.parse(localStorage.getItem("sp_pomo")) || null; } catch (e) { return null; } },
                set(v) { try { localStorage.setItem("sp_pomo", JSON.stringify(v)); } catch (e) {} } };
let s = store.get() || { phase: "focus", left: FOCUS, end: null, count: 0, day: "", paused: null };
const today = new Date().toDateString();
if (s.day !== today) { s.count = 0; s.day = today; }
const length = (p) => p === "focus" ? FOCUS : (p === "long" ? LONG : SHORT);
function beep() {
  try { const a = new AudioContext(), o = a.createOscillator(), g = a.createGain();
        o.frequency.value = 880; o.connect(g); g.connect(a.destination); g.gain.value = .15;
        o.start(); o.stop(a.currentTime + .6); } catch (e) {}
}
function remaining() { return s.end ? Math.max(0, Math.round((s.end - Date.now()) / 1000)) : s.left; }
function next() {  // süre doldu: odak bitince sayılır ve molaya geçilir; mola bitince yeni odak
  if (s.phase === "focus") { s.count += 1; s.phase = s.count % 4 === 0 ? "long" : "short"; }
  else { s.phase = "focus"; }
  s.left = length(s.phase); s.end = null; s.paused = null;
}
function render() {
  const left = remaining();
  if (s.end && left === 0) { beep(); next(); store.set(s); return render(); }
  $("time").textContent = String(Math.floor(left / 60)).padStart(2, "0") + ":" + String(left % 60).padStart(2, "0");
  const labels = { focus: "ODAK · 25 DK", short: "KISA MOLA · 5 DK", long: "UZUN MOLA · 15 DK" };
  $("mode").textContent = labels[s.phase];
  $("box").className = s.phase === "focus" ? "box" : "box brk";
  $("done").textContent = "Bugün " + s.count + " pomodoro";
  $("start").textContent = s.end ? "Duraklat" : "Başla";
  $("skip").textContent = s.phase === "focus" ? "Mola ver" : "Molayı bitir";
}
$("start").onclick = () => {
  if (s.end) { s.left = Math.max(0, Math.round((s.end - Date.now()) / 1000)); s.end = null; }
  else { s.end = Date.now() + s.left * 1000; }
  store.set(s); render();
};
$("reset").onclick = () => { s.left = length(s.phase); s.end = null; store.set(s); render(); };
$("skip").onclick = () => {
  const wasRunning = Boolean(s.end);
  if (s.phase === "focus") {          // odağı yarıda kes: kalan süre saklanır, 5 dk mola başlar
    s.paused = remaining(); s.phase = "short"; s.left = SHORT;
  } else {                            // molayı bitir: yarıda kalan odak kaldığı yerden sürer
    s.phase = "focus"; s.left = s.paused || FOCUS; s.paused = null;
  }
  s.end = wasRunning ? Date.now() + s.left * 1000 : null;
  store.set(s); render();
};
store.set(s); render(); setInterval(render, 1000);
</script></body></html>"""


def render_pomodoro() -> None:
    """Pomodoro sayacı (25 dk odak, 5 dk mola, her 4 turda 15 dk). Tamamen tarayıcıda çalışır."""
    import streamlit.components.v1 as components

    components.html(POMODORO_HTML, height=128)


def verification_note(quiz) -> str:
    """Sınavın doğrulama durumunu tek satırda anlatır (HTML)."""
    if quiz.verified is None:
        return ""
    if not quiz.verified:
        return '<div class="sp-warn">Doğrulama şu an yapılamadı; soruları notlarınla karşılaştır.</div>'
    flagged = sum(q.flag is not None for q in quiz.questions)
    if not flagged:
        return '<div class="sp-small">Sorular ikinci bir kontrolden geçti; şüpheli soru bulunmadı.</div>'
    return (f'<div class="sp-warn">Kontrolde {flagged} soru şüpheli bulundu; sonuçta gerekçesiyle '
            "işaretlenir ve zayıf konu raporuna katılmaz.</div>")


def render_weak_topics(stats) -> None:
    """Konu başına başarı çubuğu; zayıf konular turuncu."""
    for s in stats:
        pct = round(s.rate * 100)
        color = "#B4441A" if s.weak else ("#8A5A00" if pct < 80 else "#166534")
        st.markdown(
            f'<div class="sp-topic"><div class="n"><b>{html.escape(s.topic)}</b>'
            f'<span>{s.correct}/{s.total} doğru · %{pct}</span></div>'
            f'<div class="bar"><div style="width:{max(pct, 3)}%;background:{color}"></div></div></div>',
            unsafe_allow_html=True,
        )
