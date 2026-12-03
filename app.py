"""StudyPulse arayüzü (E yerleşimi).

Sol panel: ders seçimi, ÇALIŞ menüsü ve en altta İngilizce alevi.
Orta: seçilen araç. Sağ panel: ders programı ve sınav takvimi (her zaman görünür).

Bu dosya yalnızca ekranı çizer; iş mantığı ``studypulse.service.StudyService``,
veri erişimi ``studypulse.storage`` içindedir. Çalıştırmak için: ``streamlit run app.py``
"""

import html
import logging
import sys
from datetime import time, timedelta
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from studypulse.auth import AuthError, AuthService  # noqa: E402
from studypulse.config import ConfigError, Settings  # noqa: E402
from studypulse.features.english import LEVELS  # noqa: E402
from studypulse.features.export import summary_to_pdf  # noqa: E402
from studypulse.features.summary import NotEnoughContextError  # noqa: E402
from studypulse.llm import FallbackClient, ProviderError, StructuredOutputError  # noqa: E402
from studypulse.llm.openai_compat import OpenAICompatibleClient  # noqa: E402
from studypulse.rag import OpenAICompatibleEmbedder  # noqa: E402
from studypulse.schemas import GeneralAnswer, Quiz, Summary  # noqa: E402
from studypulse.service import StudyService  # noqa: E402
from studypulse.storage import EXAM_KINDS, WEEKDAYS, InMemoryRepository, today_tr  # noqa: E402
from studypulse.storage.supabase_repo import SupabaseRepository  # noqa: E402
from ui.components import (  # noqa: E402
    CSS,
    course_color,
    quiz_stepper,
    render_brand,
    render_chat,
    render_class,
    render_english_box,
    render_exam,
    render_flashcards,
    render_plan,
    render_results,
    render_summary,
)

load_dotenv()
st.set_page_config(page_title="StudyPulse", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)
ss = st.session_state
MODEL_ERRORS = (StructuredOutputError, NotEnoughContextError, ValueError, ProviderError)
MODES = {"Notlarım": "notes", "Metin yapıştır": "paste", "Genel bilgi": "general"}
PAGES = [
    ("home", "Ana sayfa"), ("chat", "Sohbet"), ("summary", "Özet hazırla"),
    ("quiz", "Test hazırla"), ("cards", "Bilgi kartları"), ("plan", "Çalışma planı"),
    ("sources", "Kaynaklarım"),
]
MONTHS = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
          "Eylül", "Ekim", "Kasım", "Aralık")


# --- Oturum nesneleri ------------------------------------------------------------
@st.cache_resource
def _settings() -> Settings:
    return Settings.from_env()


def _service(settings: Settings) -> StudyService:
    """Her tarayıcı oturumuna ayrı hizmet. Yedek model tanımlıysa birincil yoğunken ona geçilir."""
    if "service" not in ss:
        clients = [OpenAICompatibleClient(settings)]
        if settings.llm_fallback_model:
            clients.append(OpenAICompatibleClient(settings, model=settings.llm_fallback_model))
        ss.service = StudyService(FallbackClient(clients), OpenAICompatibleEmbedder(settings))
    return ss.service


def _auth(settings: Settings) -> AuthService | None:
    if not settings.database_enabled:
        return None
    if "auth_service" not in ss:
        ss.auth_service = AuthService(settings)
    return ss.auth_service


try:
    settings = _settings()
    service = _service(settings)
    auth = _auth(settings)
except (ConfigError, AuthError) as err:
    st.error(f"Ayarlar eksik: {err}. `.env.example` dosyasını `.env` olarak kopyalayın.")
    st.stop()

today = today_tr()
if auth and auth.user:
    repo = SupabaseRepository(auth.client)
elif ss.get("guest"):
    repo = ss.setdefault("guest_repo", InMemoryRepository())  # girişsiz deneme: yalnızca bu sekme
else:
    repo = None


def go(page: str, **extra) -> None:
    """Orta alandaki sayfayı değiştirir."""
    ss.page = page
    ss.update(extra)
    st.rerun()


def flash_messages() -> None:
    """Önceki adımdan kalan bildirimleri bir kez gösterir."""
    if "flash" in ss:
        message, warnings = ss.pop("flash")
        st.success(message)
        for warning in warnings:
            st.warning(warning)


# --- Giriş sayfası ----------------------------------------------------------------
def landing() -> None:
    """Giriş yapılmamışken: kısa tanıtım, giriş formu ve girişsiz deneme."""
    render_brand()
    left, right = st.columns([1.3, 1], gap="large")
    with left:
        st.markdown(
            '<div class="sp-h1">Notlarından çalış, programın ve sınavların hep önünde.</div>'
            '<div class="sp-small">PDF ders notlarını yükle ya da sadece bir konu yaz; sayfa kaynaklı '
            "özet, sohbet, test, bilgi kartları ve sınav tarihine göre çalışma planı al. Her gün "
            "10 İngilizce soruyla serini koru.</div>",
            unsafe_allow_html=True,
        )
    with right, st.container(border=True):
        if auth is None:
            st.info("Veritabanı ayarlı değil; yalnızca girişsiz mod çalışır.")
        else:
            mode = st.radio("Hesap", ["Giriş yap", "Hesap oluştur"], horizontal=True)
            with st.form("login_form"):
                email = st.text_input("E-posta")
                password = st.text_input("Şifre (en az 8 karakter)", type="password")
                if st.form_submit_button(mode, type="primary"):
                    try:
                        (auth.sign_in if mode == "Giriş yap" else auth.sign_up)(email, password)
                        st.rerun()
                    except AuthError as err:
                        st.error(str(err))
            st.caption("Yalnızca e-posta adresin saklanır. PDF dosyaların saklanmaz.")
        if st.button("Girişsiz dene", width="stretch"):
            ss.guest = True
            st.rerun()
        st.caption("Girişsiz modda her şey bu sekmede kalır; sayfa yenilenince silinir.")


if repo is None:
    landing()
    st.stop()


courses = repo.list_courses()
course_names = {c.id: c.name for c in courses}
course_index = {c.id: i for i, c in enumerate(courses)}
streak = service.streak(repo, today)


# --- Sol panel ---------------------------------------------------------------------
with st.sidebar:
    render_brand()
    st.markdown('<div class="sp-label">DERS</div>', unsafe_allow_html=True)
    course = None
    if "pending_course" in ss:  # yeni eklenen ders: seçim kutusu oluşturulmadan önce seç
        ss.course_sel = ss.pop("pending_course")
    if courses:
        course = st.selectbox(
            "Ders", courses, format_func=lambda c: c.name, label_visibility="collapsed", key="course_sel"
        )
    else:
        st.caption("Henüz ders yok.")
    with st.popover("+ Ders ekle", width="stretch"):
        with st.form("new_course_form", clear_on_submit=True):
            name = st.text_input("Ders adı", max_chars=80, placeholder="ör. Fizik II")
            files = st.file_uploader(
                "Notlar (isteğe bağlı: PDF/TXT/MD)", type=["pdf", "txt", "md"], accept_multiple_files=True
            )
            if st.form_submit_button("Dersi oluştur", type="primary"):
                try:
                    new_course = repo.create_course(name)
                    errors = []
                    if files:
                        with st.spinner("Notlar işleniyor..."):
                            report = service.add_sources(
                                repo, new_course, [(f.name, f.getvalue()) for f in files]
                            )
                        errors = report.errors
                    ss.flash = (f"{new_course.name} eklendi.", errors)
                    ss.pending_course = new_course
                    go("sources" if not files else "home")
                except ValueError as err:
                    st.error(str(err))

    st.markdown('<div class="sp-label">ÇALIŞ</div>', unsafe_allow_html=True)
    current = ss.get("page", "home")
    for key, label in PAGES:
        prefix = "navon" if current == key else "nav"
        with st.container(key=f"{prefix}_{key}"):
            if st.button(label, key=f"navbtn-{key}", width="stretch"):
                go(key)

    render_english_box(streak, today)
    ss.setdefault("eng_level", "B1")
    level = st.selectbox("Seviye", LEVELS, key="eng_level")
    with st.container(key="engbtn"):
        label = "Bugünün sonucu" if streak.done_today else f"Bugünün 10 sorusu · {level}"
        if st.button(label, key="eng-open", width="stretch"):
            go("english")

    st.divider()
    if auth and auth.user:
        st.caption(auth.user.email)
        if st.button("Çıkış yap"):
            auth.sign_out()
            ss.clear()
            st.rerun()
    elif st.button("Girişsiz moddan çık"):
        ss.clear()
        st.rerun()


# --- Kaynak modu ---------------------------------------------------------------------
def selected_files(c) -> list[str] | None:
    """Kaynaklarım sayfasında işaretli dosyalar (hiç ayarlanmadıysa hepsi)."""
    return ss.get(f"sel-{c.id}")


def source_bar(allow_general: bool = True) -> bool:
    """Notlarım / Metin yapıştır / Genel bilgi seçimi; seçilen modu hizmete uygular.

    Returns:
        Araç çalışmaya hazırsa True.
    """
    options = list(MODES) if allow_general else ["Notlarım", "Metin yapıştır"]
    if ss.get("src_mode") not in options:
        ss.src_mode = options[0]
    label = f"Notlarım ({course.name})" if course else "Notlarım"
    mode = st.radio(
        "Kaynak", options, horizontal=True, key="src_mode",
        format_func=lambda m: label if m == "Notlarım" else m,
    )
    if mode == "Notlarım":
        if course is None:
            st.info("Önce sol panelden bir ders ekle ya da **Genel bilgi** / **Metin yapıştır** seç.")
            return False
        sources = repo.list_sources(course.id)
        if not sources:
            st.info(f"{course.name} dersinde kaynak yok. **Kaynaklarım**'dan PDF ekle.")
            return False
        service.use_notes(repo, course, selected_files(course))
        return True
    if mode == "Metin yapıştır":
        text = st.text_area("Metni yapıştır", height=140, key="paste_text",
                            placeholder="Ders notundan, kitaptan ya da bir sayfadan kopyaladığın metin")
        if st.button("Bu metni kullan"):
            try:
                n = service.use_paste(text)
                ss.paste_ready = True
                st.success(f"Metin hazır ({n} bölüm). Cevaplar bu metne dayanacak.")
            except ValueError as err:
                st.warning(str(err))
        return bool(ss.get("paste_ready")) and service.use_pasted()
    service.use_general()
    st.markdown(
        '<div class="sp-warn">Genel bilgi: cevaplar notlarından değil modelden gelir ve '
        '"Genel bilgi · kontrol et" etiketiyle gösterilir. Model hata yapabilir.</div>',
        unsafe_allow_html=True,
    )
    return True


def save(kind: str, title: str, payload: dict):
    """Dersi seçiliyse çalışmayı kaydeder (genel bilgi modunda ders yoksa kaydetmez)."""
    if course is None:
        return None
    return repo.save_item(course.id, kind, title, payload)


# --- Sayfalar -------------------------------------------------------------------------
def page_home() -> None:
    st.markdown(
        f'<div class="sp-date">{WEEKDAYS[today.weekday()]}, {today.day} {MONTHS[today.month - 1]}</div>'
        '<div class="sp-h1">Merhaba, ne çalışıyoruz?</div>',
        unsafe_allow_html=True,
    )
    with st.container(border=True):
        with st.form("home_ask", clear_on_submit=True, border=False):
            ask_col, btn_col = st.columns([5, 1], vertical_alignment="bottom")
            question = ask_col.text_input("Konu ya da soru yaz", placeholder="Konu ya da soru yaz: ör. Lenz yasası")
            if btn_col.form_submit_button("Başla", type="primary") and question.strip():
                go("chat", pending_question=question)
        st.caption("Sohbette kaynağı seçebilirsin: Notlarım · Metin yapıştır · Genel bilgi")

    upcoming = [e for e in repo.list_exams() if e.exam_date >= today]
    todays = [s for s in repo.list_schedule() if s.weekday == today.weekday()]
    cols = st.columns(3)
    cards = [
        ("YAKLAŞAN SINAV",
         f"{course_names.get(upcoming[0].course_id, '?')} · {upcoming[0].kind}" if upcoming else "Sınav yok",
         f"{(upcoming[0].exam_date - today).days} gün kaldı" if upcoming else "Sağ panelden ekleyebilirsin"),
        ("BUGÜNKÜ DERSLER", f"{len(todays)} ders",
         ", ".join(course_names.get(s.course_id, "?") for s in todays[:2]) or "Bugün ders yok"),
        ("İNGİLİZCE", f"{streak.days} gün seri",
         "Bugün tamam" if streak.done_today else "Bugünün 10 sorusu seni bekliyor"),
    ]
    for col, (k, v, s) in zip(cols, cards):
        col.markdown(
            f'<div class="sp-card"><div class="k">{k}</div><div class="v">{html.escape(v)}</div>'
            f'<div class="sp-small">{html.escape(s)}</div></div>',
            unsafe_allow_html=True,
        )
    st.markdown('<div class="sp-panel" style="margin-top:18px">Son çalışmaların</div>', unsafe_allow_html=True)
    items = repo.list_items()
    if not items:
        st.caption("Henüz kayıtlı çalışma yok. Soldan bir araç seç: özet, test ya da bilgi kartları.")
    for item in items[:6]:
        label = f"{item.title} · {course_names.get(item.course_id, '')}"
        if st.button(label, key=f"recent-{item.id}", width="stretch"):
            go("saved", saved_id=item.id)


def page_chat() -> None:
    st.markdown('<div class="sp-panel">Sohbet</div>', unsafe_allow_html=True)
    ready = source_bar()
    history = ss.setdefault("chat_history", [])
    render_chat(history)
    question = ss.pop("pending_question", None)
    with st.form("ask_form", clear_on_submit=True):
        typed = st.text_input("Soru", max_chars=500, label_visibility="collapsed",
                              placeholder="Bir soru sor…")
        if st.form_submit_button("Sor", type="primary"):
            question = typed
    if question and question.strip():
        if not ready:
            st.warning("Önce kaynağı hazırla.")
            return
        try:
            with st.spinner("Cevap hazırlanıyor..."):
                result, _ = service.ask(question)
            if result is None:
                history.append({"q": question, "a": "Seçili kaynaklarda bu soruyla ilgili bir bölüm bulamadım. "
                                                    "İstersen kaynağı **Genel bilgi** yap."})
            elif isinstance(result.value, GeneralAnswer):
                a = result.value
                note = "" if a.confident else " (Model bu cevaptan emin değil.)"
                history.append({"q": question, "a": a.answer + note, "explanation": a.explanation,
                                "general": True})
            else:
                a = result.value
                history.append({"q": question, "a": a.answer, "explanation": a.explanation,
                                "sources": [s.model_dump() for s in a.sources]})
            st.rerun()
        except MODEL_ERRORS as err:
            st.warning(str(err) or "Cevap üretilemedi, tekrar dene.")


def page_summary() -> None:
    st.markdown('<div class="sp-panel">Özet hazırla</div>', unsafe_allow_html=True)
    st.caption("Özet her zaman kaynağa dayanır; genel bilgi modu yoktur.")
    if not source_bar(allow_general=False):
        return
    topic = st.text_input("Konu (boş = bütün seçili kaynaklar)", placeholder="ör. indüksiyon")
    if st.button("Özet çıkar", type="primary"):
        try:
            with st.spinner("Özet hazırlanıyor..."):
                result, _ = service.summarize(topic)
            ss.last_summary = result.value
            save("summary", f"Özet: {result.value.title}", result.value.model_dump(mode="json"))
        except MODEL_ERRORS as err:
            st.warning(str(err) or "Özet üretilemedi, tekrar dene.")
    if "last_summary" in ss:
        with st.container(border=True):
            render_summary(ss.last_summary)
        st.download_button("PDF olarak indir", data=summary_to_pdf(ss.last_summary),
                           file_name="studypulse-ozet.pdf", mime="application/pdf")


def page_quiz() -> None:
    st.markdown('<div class="sp-panel">Test hazırla</div>', unsafe_allow_html=True)
    ready = source_bar()
    topic = st.text_input("Konu", placeholder="ör. Faraday yasası (notlarda boş bırakılabilir)")
    if st.button("10 soruluk test hazırla", type="primary", disabled=not ready):
        try:
            with st.spinner("Sorular hazırlanıyor..."):
                ss.quiz = (service.quiz(topic).value, topic.strip() or "bütün notlar")
            ss.quiz_n = ss.get("quiz_n", 0) + 1
        except MODEL_ERRORS as err:
            st.warning(str(err) or "Sorular üretilemedi, tekrar dene.")
    if "quiz" in ss:
        quiz, topic_name = ss.quiz
        name = f"quiz_{ss.quiz_n}"
        choices = quiz_stepper(name, "Test", quiz.questions)
        if choices is not None:
            correct = render_results(quiz.questions, choices)
            st.markdown(f"**{correct}/{len(quiz.questions)} doğru.**")
            if not ss.get(f"{name}_stored"):
                save("quiz", f"Test: {topic_name} · {correct}/{len(quiz.questions)}",
                     {"quiz": quiz.model_dump(mode="json"), "choices": choices})
                ss[f"{name}_stored"] = True


def page_cards() -> None:
    st.markdown('<div class="sp-panel">Bilgi kartları</div>', unsafe_allow_html=True)
    ready = source_bar()
    topic = st.text_input("Konu", placeholder="ör. Lenz yasası (notlarda boş bırakılabilir)")
    if st.button("Kartları hazırla", type="primary", disabled=not ready):
        try:
            with st.spinner("Kartlar hazırlanıyor..."):
                deck = service.flashcards(topic).value
            ss.deck = deck.model_dump(mode="json")
            ss.deck_n = ss.get("deck_n", 0) + 1
            save("flashcards", f"Bilgi kartları: {deck.topic} · {len(deck.cards)}", ss.deck)
        except MODEL_ERRORS as err:
            st.warning(str(err) or "Kartlar üretilemedi, tekrar dene.")
    if "deck" in ss:
        render_flashcards(f"deck_{ss.deck_n}", ss.deck["cards"])


def page_plan() -> None:
    st.markdown('<div class="sp-panel">Çalışma planı</div>', unsafe_allow_html=True)
    if course is None:
        st.info("Plan için sol panelden bir ders seç.")
        return
    exams = [e for e in repo.list_exams() if e.course_id == course.id and e.exam_date > today]
    if not exams:
        st.info(f"{course.name} için ileri tarihli sınav yok. Sağ paneldeki **Sınav takvimi**'nden ekle.")
        return
    exam = st.selectbox("Hangi sınav için?", exams, format_func=lambda e: f"{e.kind} · {e.exam_date:%d.%m.%Y}")
    st.caption("Konuları model notlarından çıkarır, günlere kod dağıtır; sınavdan önceki son gün genel tekrar.")
    if st.button("Planı oluştur", type="primary"):
        try:
            with st.spinner("Konular çıkarılıyor..."):
                _, days = service.study_plan(repo, course, exam, today)
            payload = {"days": [{"day": d.day.isoformat(), "review": d.review,
                                 "topics": [t.model_dump(mode="json") for t in d.topics]} for d in days]}
            item = save("plan", f"Plan: {exam.kind} {exam.exam_date:%d.%m}", payload)
            go("saved", saved_id=item.id)
        except MODEL_ERRORS as err:
            st.warning(str(err) or "Plan üretilemedi, tekrar dene.")


def page_sources() -> None:
    st.markdown('<div class="sp-panel">Kaynaklarım</div>', unsafe_allow_html=True)
    if course is None:
        st.info("Önce sol panelden **+ Ders ekle**.")
        return
    st.caption(f"{course.name} · Sohbet, özet ve test yalnızca işaretli kaynakları kullanır. "
               "PDF'in kendisi saklanmaz; yalnızca metin parçaları ve vektörleri saklanır.")
    files = st.file_uploader("PDF, TXT veya MD ekle (en fazla 10 MB)", type=["pdf", "txt", "md"],
                             accept_multiple_files=True, key=f"up-{course.id}")
    if files and st.button("Ekle", type="primary"):
        with st.spinner("Kaynak işleniyor..."):
            report = service.add_sources(repo, course, [(f.name, f.getvalue()) for f in files])
        ss.flash = (f"{report.chunks} bölüm eklendi.", report.errors)
        st.rerun()
    sources = repo.list_sources(course.id)
    if not sources:
        st.info("Bu derste kaynak yok.")
        return
    chosen = []
    for s in sources:
        box, trash = st.columns([6, 1], vertical_alignment="center")
        if box.checkbox(f"{s.file} · {s.pages} sayfa", value=True, key=f"src-{course.id}-{s.file}"):
            chosen.append(s.file)
        with trash, st.popover("Sil"):
            st.write(f"**{s.file}** ve bütün parçaları silinecek. Bu geri alınamaz.")
            if st.button("Evet, sil", key=f"del-{course.id}-{s.file}", type="primary"):
                repo.delete_source(course.id, s.file)
                st.rerun()
    ss[f"sel-{course.id}"] = chosen


def page_english() -> None:
    level = ss.get("eng_level", "B1")
    st.markdown(f'<div class="sp-panel">Günlük İngilizce · {level}</div>', unsafe_allow_html=True)
    st.caption("10 soru: 4 kelime, 4 dil bilgisi, 2 kısa okuma. Bitirince alevin yanar. "
               "Sorular modelin genel bilgisinden gelir; açıklamalar Türkçe.")
    key = f"eng_{today}_{level}"
    if key not in ss:
        if st.button("Soruları hazırla", type="primary"):
            try:
                with st.spinner("Sorular hazırlanıyor..."):
                    ss[key] = service.english_quiz(level, today).value
                st.rerun()
            except MODEL_ERRORS as err:
                st.warning(str(err) or "Sorular üretilemedi, tekrar dene.")
        return
    quiz = ss[key]
    choices = quiz_stepper(f"{key}_run", "English", quiz.questions)
    if choices is not None:
        if not ss.get(f"{key}_saved"):
            service.submit_english(repo, today, level, quiz, choices)
            ss[f"{key}_saved"] = True
            st.rerun()  # alev sol panelde hemen yansısın
        correct = render_results(quiz.questions, choices)
        st.markdown(f"**{correct}/{len(quiz.questions)} doğru.** Alevin bugün için yandı.")


def page_saved() -> None:
    item = next((i for i in repo.list_items() if i.id == ss.get("saved_id")), None)
    if item is None:
        st.info("Kayıt bulunamadı.")
        return
    st.markdown(f'<div class="sp-panel">{html.escape(item.title)}</div>'
                f'<div class="sp-small">{html.escape(course_names.get(item.course_id, ""))}</div>',
                unsafe_allow_html=True)
    if item.kind == "summary":
        summary = Summary.model_validate(item.payload)
        render_summary(summary)
        st.download_button("PDF olarak indir", data=summary_to_pdf(summary),
                           file_name="studypulse-ozet.pdf", mime="application/pdf")
    elif item.kind == "flashcards":
        render_flashcards(f"cards-{item.id}", item.payload["cards"])
    elif item.kind == "plan":
        render_plan(item.payload["days"], today)
    elif item.kind == "quiz":
        quiz = Quiz.model_validate(item.payload["quiz"])
        render_results(quiz.questions, item.payload["choices"])


# --- Sağ panel: ders programı ve sınav takvimi ---------------------------------------------
def right_panel() -> None:
    with st.container(border=True):
        head, edit = st.columns([3, 2], vertical_alignment="center")
        head.markdown('<div class="sp-panel">Ders programı</div>', unsafe_allow_html=True)
        entries = repo.list_schedule()
        with edit, st.popover("Düzenle"):
            if not courses:
                st.caption("Önce bir ders ekle.")
            else:
                with st.form("add_class", clear_on_submit=True):
                    c = st.selectbox("Ders", courses, format_func=lambda x: x.name)
                    day = st.selectbox("Gün", range(7), format_func=lambda d: WEEKDAYS[d])
                    t1, t2 = st.columns(2)
                    start = t1.time_input("Başlangıç", time(9, 0), step=600)
                    end = t2.time_input("Bitiş", time(10, 50), step=600)
                    room = st.text_input("Derslik", max_chars=40)
                    if st.form_submit_button("Ekle", type="primary"):
                        try:
                            repo.add_schedule(c.id, day, start, end, room)
                            st.rerun()
                        except ValueError as err:
                            st.error(str(err))
                for e in entries:
                    if st.button(f"Sil: {WEEKDAYS[e.weekday][:3]} {e.start:%H:%M} {course_names.get(e.course_id, '?')}",
                                 key=f"delclass-{e.id}"):
                        repo.delete_schedule(e.id)
                        st.rerun()
        day = st.radio("Gün", range(5), index=min(today.weekday(), 4), horizontal=True,
                       format_func=lambda d: WEEKDAYS[d][:3], label_visibility="collapsed", key="sched_day")
        todays = [e for e in entries if e.weekday == day]
        if not todays:
            st.caption("Bu gün ders yok." if entries else "Programın boş. **Düzenle** ile ders saatlerini ekle.")
        for e in todays:
            render_class(course_names.get(e.course_id, "?"), course_color(course_index.get(e.course_id, 0)),
                         f"{e.start:%H:%M}–{e.end:%H:%M}", e.room)

    with st.container(border=True):
        head, add = st.columns([3, 2], vertical_alignment="center")
        head.markdown('<div class="sp-panel">Sınav takvimi</div>', unsafe_allow_html=True)
        exams = [e for e in repo.list_exams() if e.exam_date >= today]
        with add, st.popover("+ Sınav"):
            if not courses:
                st.caption("Önce bir ders ekle.")
            else:
                with st.form("add_exam", clear_on_submit=True):
                    c = st.selectbox("Ders", courses, format_func=lambda x: x.name)
                    kind = st.selectbox("Tür", EXAM_KINDS)
                    when = st.date_input("Tarih", value=today + timedelta(days=7), min_value=today,
                                         format="DD.MM.YYYY")
                    if st.form_submit_button("Ekle", type="primary"):
                        try:
                            repo.add_exam(c.id, kind, when)
                            st.rerun()
                        except ValueError as err:
                            st.error(str(err))
                for e in exams:
                    if st.button(f"Sil: {course_names.get(e.course_id, '?')} {e.kind} {e.exam_date:%d.%m}",
                                 key=f"delexam-{e.id}"):
                        repo.delete_exam(e.id)
                        st.rerun()
        if not exams:
            st.caption("Yaklaşan sınav yok. **+ Sınav** ile vize ve finallerini ekle.")
        for e in exams[:6]:
            render_exam(course_names.get(e.course_id, "?"), e.kind, e.exam_date, (e.exam_date - today).days)
        if exams:
            st.caption("Sınava 7 gün kala **Çalışma planı** hazırlamayı unutma.")


# --- Yerleşim --------------------------------------------------------------------------
main, right = st.columns([2.7, 1], gap="large")
with right:
    right_panel()
with main:
    flash_messages()
    page = {
        "home": page_home, "chat": page_chat, "summary": page_summary, "quiz": page_quiz,
        "cards": page_cards, "plan": page_plan, "sources": page_sources,
        "english": page_english, "saved": page_saved,
    }.get(ss.get("page", "home"), page_home)
    try:
        page()
    except ProviderError as err:  # sayfalarda yakalanmayan servis hataları
        st.warning(str(err))
    except Exception as err:  # son güvenlik ağı: kullanıcıya kod yığını gösterme, konsola yaz
        if type(err).__name__ in ("RerunException", "StopException"):
            raise  # st.rerun / st.stop akış kontrolüdür, hata değil
        logging.exception("Beklenmeyen hata")
        st.error("Beklenmeyen bir hata oldu. Sayfayı yenileyip tekrar dene.")
