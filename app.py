"""StudyPulse arayüzü: Derslerim (ana sayfa) ve Ders içi (Kaynaklar · Sohbet · Stüdyo).

Bu dosya yalnızca ekranı çizer; iş mantığı ``studypulse.service.StudyService``,
veri erişimi ``studypulse.storage`` içindedir. Çalıştırmak için: ``streamlit run app.py``
"""

import html
import sys
from datetime import timedelta
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from studypulse.auth import AuthError, AuthService  # noqa: E402
from studypulse.config import ConfigError, Settings  # noqa: E402
from studypulse.features.daily import FlameState, recent_accuracy  # noqa: E402
from studypulse.features.export import summary_to_pdf  # noqa: E402
from studypulse.features.summary import NotEnoughContextError  # noqa: E402
from studypulse.llm import StructuredOutputError  # noqa: E402
from studypulse.llm.openai_compat import OpenAICompatibleClient  # noqa: E402
from studypulse.rag import OpenAICompatibleEmbedder  # noqa: E402
from studypulse.schemas import Quiz, Summary  # noqa: E402
from studypulse.service import StudyService  # noqa: E402
from studypulse.storage import Answer, InMemoryRepository, today_tr  # noqa: E402
from studypulse.storage.supabase_repo import SupabaseRepository  # noqa: E402
from ui.components import (  # noqa: E402
    CSS,
    course_card_html,
    quiz_stepper,
    render_brand,
    render_chat,
    render_flashcards,
    render_plan,
    render_results,
    render_summary,
    render_today_header,
)

load_dotenv()
st.set_page_config(page_title="StudyPulse", layout="wide", initial_sidebar_state="collapsed")
st.markdown(CSS, unsafe_allow_html=True)
ss = st.session_state
MODEL_ERRORS = (StructuredOutputError, NotEnoughContextError, ValueError)


# --- Oturum nesneleri ------------------------------------------------------------
@st.cache_resource
def _settings() -> Settings:
    return Settings.from_env()


def _service(settings: Settings) -> StudyService:
    """Her tarayıcı oturumuna ayrı hizmet."""
    if "service" not in ss:
        ss.service = StudyService(OpenAICompatibleClient(settings), OpenAICompatibleEmbedder(settings))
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


def go(view: str, course_id: str | None = None, studio: str = "chat") -> None:
    """Sayfa değiştirir."""
    ss.view, ss.course_id, ss.studio = view, course_id, studio
    st.rerun()


def flash_messages() -> None:
    """Önceki adımdan kalan bildirimleri bir kez gösterir."""
    if "flash" in ss:
        message, warnings = ss.pop("flash")
        st.success(message)
        for warning in warnings:
            st.warning(warning)


# --- Üst çubuk --------------------------------------------------------------------
brand_col, _, account_col = st.columns([3, 5, 1.6], vertical_alignment="center")
with brand_col:
    render_brand()
with account_col:
    if auth and auth.user:
        with st.popover("Hesap"):
            st.caption(auth.user.email)
            if st.button("Çıkış yap"):
                auth.sign_out()
                ss.clear()
                st.rerun()
    elif ss.get("guest"):
        if st.button("Girişsiz moddan çık"):
            ss.clear()
            st.rerun()


# --- Giriş sayfası ----------------------------------------------------------------
def landing() -> None:
    """Giriş yapılmamışken: kısa tanıtım, giriş formu ve girişsiz deneme."""
    left, right = st.columns([1.3, 1], gap="large")
    with left:
        st.markdown(
            '<div class="sp-h1">Notlarından çalış, sınava kadar alevi söndürme.</div>'
            '<div class="sp-sub">PDF ders notlarını yükle; sayfa kaynaklı özet, sohbet, kısa sınav, '
            "bilgi kartları ve sınav tarihine göre çalışma planı al. Her gün 10 soruluk testle "
            "serini koru.</div>",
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


# --- Derslerim (ana sayfa) ----------------------------------------------------------
def new_course_form() -> None:
    """Yeni ders: ad, sınav tarihi, notlar → soru bankası."""
    with st.form("new_course_form", clear_on_submit=True):
        name = st.text_input("Ders adı", max_chars=80)
        exam = st.date_input(
            "Sınav tarihi",
            value=today + timedelta(days=7),
            min_value=today + timedelta(days=1),
            format="DD.MM.YYYY",
        )
        files = st.file_uploader(
            "Ders notları (PDF/TXT/MD)", type=["pdf", "txt", "md"], accept_multiple_files=True
        )
        st.caption("Notlardan bir kez 30 soruluk banka üretilir (yaklaşık 1 dakika).")
        if st.form_submit_button("Dersi oluştur", type="primary"):
            try:
                with st.spinner("Notlar okunuyor, soru bankası hazırlanıyor..."):
                    report = service.create_course(
                        repo, name, exam, [(f.name, f.getvalue()) for f in files or []], today
                    )
                ss.flash = (
                    f"{report.course.name}: {report.questions} soru hazır ({report.tokens} token).",
                    report.index.errors + report.errors,
                )
                go("course", report.course.id)
            except ValueError as err:
                st.error(str(err))


def home() -> None:
    """Ders kartları: sınav tarihi, kaynak sayısı ve seri."""
    courses = repo.list_courses()
    statuses = {c.id: service.flame(repo, c, today) for c in courses}
    waiting = sum(s.state in (FlameState.WAITING, FlameState.OUT) for s in statuses.values())
    title_col, button_col = st.columns([4, 1.4], vertical_alignment="bottom")
    title_col.markdown(
        '<div class="sp-h1">Derslerim</div><div class="sp-sub">Yaklaşan sınava göre sıralı'
        + (f" · bugün {waiting} dersin testi bekliyor" if waiting else "")
        + "</div>",
        unsafe_allow_html=True,
    )
    with button_col, st.popover("Yeni ders"):
        new_course_form()
    flash_messages()

    if not courses:
        st.info("Henüz dersin yok. **Yeni ders** ile ders adı, sınav tarihi ve notlarını ekle.")
        return
    cols = st.columns(4)
    for i, course in enumerate(courses):
        status = statuses[course.id]
        sources = repo.list_sources(course.id)
        meta = (
            f"Sınav {course.exam_date:%d.%m} · {len(sources)} kaynak · "
            f"{max(status.days_left, 0)} gün kaldı"
        )
        with cols[i % 4], st.container(border=True):
            st.markdown(course_card_html(i, course.name, status.streak, meta), unsafe_allow_html=True)
            if st.button("Dersi aç", key=f"open-{course.id}", width="stretch"):
                go("course", course.id)


# --- Ders içi: Kaynaklar · Orta alan · Stüdyo -----------------------------------------
def sources_panel(course) -> list[str]:
    """Kaynak listesi (seç / ekle / sil); seçili dosya adlarını döndürür."""
    st.markdown('<div class="sp-panel-title">Kaynaklar</div>', unsafe_allow_html=True)
    with st.popover("+ Kaynak ekle"):
        files = st.file_uploader(
            "PDF, TXT veya MD", type=["pdf", "txt", "md"], accept_multiple_files=True,
            key=f"add-{course.id}",
        )
        if files and st.button("Ekle", type="primary", key=f"add-btn-{course.id}"):
            with st.spinner("Kaynak işleniyor..."):
                report = service.add_sources(repo, course, [(f.name, f.getvalue()) for f in files])
            ss.flash = (f"{report.chunks} bölüm eklendi.", report.errors)
            st.rerun()
    sources = repo.list_sources(course.id)
    if not sources:
        st.caption("Bu derste kaynak yok. Yukarıdan PDF ekle.")
    selected = []
    for s in sources:
        box, trash = st.columns([5, 1], vertical_alignment="center")
        if box.checkbox(f"{s.file} · {s.pages} sf.", value=True, key=f"src-{course.id}-{s.file}"):
            selected.append(s.file)
        with trash, st.popover("✕", help="Kaynağı sil"):
            st.write(f"**{s.file}** ve bütün parçaları silinecek. Bu geri alınamaz.")
            if st.button("Evet, sil", key=f"del-{course.id}-{s.file}", type="primary"):
                repo.delete_source(course.id, s.file)
                st.rerun()
    st.caption("Cevaplar yalnızca işaretli kaynaklardan gelir. Kişisel veri içeren dosya yükleme.")
    return selected


def studio_panel(course, status) -> None:
    """Günün testi, araçlar ve kaydedilen çalışmalar."""
    st.markdown('<div class="sp-panel-title">Stüdyo</div>', unsafe_allow_html=True)
    label = "Günün testi · tamamlandı" if status.completed_today else "Günün testi · alevi yak"
    if st.button(label, key="studio-daily", type="primary", width="stretch"):
        go("course", course.id, "daily")
    left, right = st.columns(2)
    for col, key, text in [
        (left, "summary", "Özet"),
        (right, "quiz", "Kısa sınav"),
        (left, "cards", "Bilgi kartları"),
        (right, "plan", "Çalışma planı"),
    ]:
        if col.button(text, key=f"studio-{key}", width="stretch"):
            go("course", course.id, key)
    if ss.get("studio", "chat") != "chat" and st.button("Sohbete dön", width="stretch"):
        go("course", course.id, "chat")
    items = repo.list_items(course.id)
    if items:
        st.markdown(
            '<div class="sp-small" style="margin-top:14px;font-weight:700">KAYDEDİLENLER</div>',
            unsafe_allow_html=True,
        )
        for item in items[:10]:
            if st.button(item.title, key=f"item-{item.id}", width="stretch"):
                go("course", course.id, f"saved:{item.id}")


def chat_view(course) -> None:
    """Notlara soru sor; cevaplar sayfa kaynaklı."""
    st.markdown(
        '<div class="sp-panel-title">Sohbet</div>'
        '<div class="sp-small">Cevaplar notlarının dışına çıkmaz.</div>',
        unsafe_allow_html=True,
    )
    history = ss.setdefault(f"chat-{course.id}", [])
    if not history:
        st.caption('Örnek: "Lenz yasası neden eksi işaretiyle gösteriliyor?"')
    render_chat(history)
    with st.form(f"ask-{course.id}", clear_on_submit=True):
        question = st.text_input(
            "Notlarına bir soru sor", max_chars=500, label_visibility="collapsed",
            placeholder="Notlarına bir soru sor…",
        )
        if st.form_submit_button("Sor", type="primary"):
            try:
                with st.spinner("Notlarda aranıyor..."):
                    result, _ = service.ask(question)
                if result is None:
                    history.append(
                        {"q": question, "a": "Yüklediğin notlarda bu soruyla ilgili bir bölüm bulamadım."}
                    )
                else:
                    a = result.value
                    history.append(
                        {
                            "q": question,
                            "a": a.answer,
                            "explanation": a.explanation,
                            "sources": [s.model_dump() for s in a.sources],
                        }
                    )
                st.rerun()
            except MODEL_ERRORS as err:
                st.warning(str(err) or "Cevap üretilemedi, tekrar dene.")


def daily_view(course, status) -> None:
    """İstatistikler, gün şeridi ve günün 10 sorusu."""
    results = repo.list_daily_results(course.id)
    render_today_header(
        status, course.streak_start, course.exam_date, {r.day for r in results}, today,
        recent_accuracy(results),
    )
    key = f"daily_{course.id}_{today}"
    if f"{key}_questions" not in ss:
        ss[f"{key}_questions"] = service.daily_questions(repo, course)
    daily = ss[f"{key}_questions"]
    if not daily:
        st.warning("Bu dersin soru bankası boş.")
    elif f"{key}_saved" in ss:
        correct = render_results([s.question for s in daily], ss[f"{key}_saved"])
        st.markdown(f"**{correct}/{len(daily)} doğru.** Yanlışların yarın tekrar gelecek.")
    else:
        choices = quiz_stepper(key, "Günün testi", [s.question for s in daily])
        if choices is not None:
            answers = [Answer(s.id, c, c == s.question.correct_index) for s, c in zip(daily, choices)]
            service.submit_daily(repo, course, answers, today)
            ss[f"{key}_saved"] = choices
            st.rerun()


def summary_view(course) -> None:
    """Konuya göre özet; üretilen özet kaydedilir."""
    st.markdown('<div class="sp-panel-title">Özet</div>', unsafe_allow_html=True)
    topic = st.text_input("Konu (boş = bütün seçili kaynaklar)", placeholder="ör. indüksiyon")
    if st.button("Özet çıkar", type="primary"):
        try:
            with st.spinner("Özet hazırlanıyor..."):
                result, _ = service.summarize(topic)
            item = repo.save_item(
                course.id, "summary", f"Özet: {result.value.title}", result.value.model_dump(mode="json")
            )
            go("course", course.id, f"saved:{item.id}")
        except MODEL_ERRORS as err:
            st.warning(str(err) or "Özet üretilemedi, tekrar dene.")


def quiz_view(course) -> None:
    """Konuya göre 10 soruluk sınav; sonuç kaydedilir."""
    st.markdown('<div class="sp-panel-title">Kısa sınav</div>', unsafe_allow_html=True)
    topic = st.text_input(
        "Hangi konudan sorulsun? (boş = bütün seçili kaynaklar)", placeholder="ör. Faraday yasası"
    )
    if st.button("10 soruluk sınav hazırla", type="primary"):
        try:
            with st.spinner("Sorular hazırlanıyor..."):
                ss.topic_quiz = (service.topic_quiz(topic).value, topic or "bütün notlar")
            ss.topic_quiz_n = ss.get("topic_quiz_n", 0) + 1
        except MODEL_ERRORS as err:
            st.warning(str(err) or "Sorular üretilemedi, tekrar dene.")
    if "topic_quiz" in ss:
        quiz, topic_name = ss.topic_quiz
        name = f"topic_{ss.topic_quiz_n}"
        choices = quiz_stepper(name, "Kısa sınav", quiz.questions)
        if choices is not None:
            correct = render_results(quiz.questions, choices)
            st.markdown(f"**{correct}/{len(quiz.questions)} doğru.**")
            if not ss.get(f"{name}_stored"):
                repo.save_item(
                    course.id, "quiz", f"Kısa sınav: {topic_name} · {correct}/{len(quiz.questions)}",
                    {"quiz": quiz.model_dump(mode="json"), "choices": choices},
                )
                ss[f"{name}_stored"] = True


def cards_view(course) -> None:
    """Bilgi kartı destesi üretir ve kaydeder."""
    st.markdown('<div class="sp-panel-title">Bilgi kartları</div>', unsafe_allow_html=True)
    topic = st.text_input("Konu (boş = temel kavramlar)", placeholder="ör. Lenz yasası")
    if st.button("Kartları hazırla", type="primary"):
        try:
            with st.spinner("Kartlar hazırlanıyor..."):
                deck = service.flashcards(topic).value
            item = repo.save_item(
                course.id, "flashcards", f"Bilgi kartları: {deck.topic} · {len(deck.cards)}",
                deck.model_dump(mode="json"),
            )
            go("course", course.id, f"saved:{item.id}")
        except MODEL_ERRORS as err:
            st.warning(str(err) or "Kartlar üretilemedi, tekrar dene.")


def plan_view(course) -> None:
    """Sınav tarihine göre gün gün plan."""
    st.markdown(
        f'<div class="sp-panel-title">Çalışma planı</div><div class="sp-small">Bugünden sınava '
        f"({course.exam_date:%d.%m}) kadar konular günlere dağıtılır; son gün genel tekrar.</div>",
        unsafe_allow_html=True,
    )
    if st.button("Planı oluştur", type="primary"):
        try:
            with st.spinner("Konular çıkarılıyor..."):
                _, days = service.study_plan(repo, course, today)
            payload = {
                "days": [
                    {
                        "day": d.day.isoformat(),
                        "review": d.review,
                        "topics": [t.model_dump(mode="json") for t in d.topics],
                    }
                    for d in days
                ]
            }
            item = repo.save_item(course.id, "plan", f"Çalışma planı · {today:%d.%m}", payload)
            go("course", course.id, f"saved:{item.id}")
        except MODEL_ERRORS as err:
            st.warning(str(err) or "Plan üretilemedi, tekrar dene.")


def saved_view(course, item_id: str) -> None:
    """Kaydedilmiş bir çalışmayı türüne göre gösterir."""
    item = next((i for i in repo.list_items(course.id) if i.id == item_id), None)
    if item is None:
        st.info("Kayıt bulunamadı.")
        return
    st.markdown(f'<div class="sp-panel-title">{html.escape(item.title)}</div>', unsafe_allow_html=True)
    if item.kind == "summary":
        summary = Summary.model_validate(item.payload)
        render_summary(summary)
        st.download_button(
            "PDF olarak indir", data=summary_to_pdf(summary),
            file_name="studypulse-ozet.pdf", mime="application/pdf",
        )
    elif item.kind == "flashcards":
        render_flashcards(f"cards-{item.id}", item.payload["cards"])
    elif item.kind == "plan":
        render_plan(item.payload["days"], today)
    elif item.kind == "quiz":
        quiz = Quiz.model_validate(item.payload["quiz"])
        render_results(quiz.questions, item.payload["choices"])


def course_page() -> None:
    """Ders içi: Kaynaklar · Sohbet/araç · Stüdyo."""
    course = next((c for c in repo.list_courses() if c.id == ss.get("course_id")), None)
    if course is None:
        go("home")
    status = service.flame(repo, course, today)

    back_col, title_col = st.columns([1.2, 8], vertical_alignment="center")
    if back_col.button("← Derslerim"):
        go("home")
    title_col.markdown(
        f'<span class="sp-course">{html.escape(course.name)}</span> &nbsp; '
        f'<span class="sp-badge {"sp-hot" if status.streak > 0 else "sp-cold"}">'
        f'{status.streak} gün seri · {"bugün tamam" if status.completed_today else "bugün bekliyor"}'
        f'</span> &nbsp; <span class="sp-muted">Sınava {max(status.days_left, 0)} gün</span>',
        unsafe_allow_html=True,
    )
    flash_messages()

    left, middle, right = st.columns([1.05, 2.3, 1.15], gap="medium")
    with left, st.container(border=True):
        selected = sources_panel(course)
    service.open_course(repo, course, selected)
    with right, st.container(border=True):
        studio_panel(course, status)
    with middle, st.container(border=True):
        view = ss.get("studio", "chat")
        if not selected and view in ("chat", "summary", "quiz", "cards"):
            st.info("En az bir kaynak seç ya da **+ Kaynak ekle** ile PDF yükle.")
        elif view == "daily":
            daily_view(course, status)
        elif view == "summary":
            summary_view(course)
        elif view == "quiz":
            quiz_view(course)
        elif view == "cards":
            cards_view(course)
        elif view == "plan":
            plan_view(course)
        elif view.startswith("saved:"):
            saved_view(course, view.split(":", 1)[1])
        else:
            chat_view(course)


# --- Yönlendirme ----------------------------------------------------------------------
if repo is None:
    landing()
elif ss.get("view") == "course":
    course_page()
else:
    home()
