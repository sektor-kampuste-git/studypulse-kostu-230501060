"""StudyPulse arayüzü.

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
from studypulse.features.export import summary_to_pdf  # noqa: E402
from studypulse.features.summary import NotEnoughContextError  # noqa: E402
from studypulse.llm import StructuredOutputError  # noqa: E402
from studypulse.llm.openai_compat import OpenAICompatibleClient  # noqa: E402
from studypulse.rag import OpenAICompatibleEmbedder  # noqa: E402
from studypulse.service import StudyService  # noqa: E402
from studypulse.storage import Answer, today_tr  # noqa: E402
from studypulse.storage.supabase_repo import SupabaseRepository  # noqa: E402
from ui.components import CSS, render_flame, render_question_form, render_results  # noqa: E402

load_dotenv()
st.set_page_config(page_title="StudyPulse", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)


# --- Oturum nesneleri ------------------------------------------------------------
@st.cache_resource
def _settings() -> Settings:
    return Settings.from_env()


def _service(settings: Settings) -> StudyService:
    """Her tarayıcı oturumuna ayrı hizmet; notlar oturumlar arasında paylaşılmaz."""
    if "service" not in st.session_state:
        st.session_state.service = StudyService(
            OpenAICompatibleClient(settings), OpenAICompatibleEmbedder(settings)
        )
    return st.session_state.service


def _auth(settings: Settings) -> AuthService | None:
    if not settings.database_enabled:
        return None
    if "auth_service" not in st.session_state:
        st.session_state.auth_service = AuthService(settings)
    return st.session_state.auth_service


try:
    settings = _settings()
    service = _service(settings)
    auth = _auth(settings)
except (ConfigError, AuthError) as err:
    st.error(f"Ayarlar eksik: {err}. `.env.example` dosyasını `.env` olarak kopyalayın.")
    st.stop()

today = today_tr()
repo = SupabaseRepository(auth.client) if auth and auth.user else None


# --- Kenar çubuğu: hesap ve dersler ---------------------------------------------------
with st.sidebar:
    st.markdown("### StudyPulse")
    if auth is None:
        st.caption("Veritabanı ayarlı değil; yalnızca özet ve kısa sınav çalışır.")
    elif auth.user is None:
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
        st.caption("Yalnızca e-posta adresin saklanır. Ders notların sunucuya kaydedilmez.")
    else:
        st.caption(f"Giriş: {auth.user.email}")
        if st.button("Çıkış yap"):
            auth.sign_out()
            st.session_state.clear()
            st.rerun()

    course = None
    if repo is not None:
        st.divider()
        courses = repo.list_courses()
        if courses:
            course = st.selectbox(
                "Ders",
                courses,
                format_func=lambda c: f"{c.name} · sınav {c.exam_date:%d.%m}",
            )
        with st.expander("Yeni ders ekle", expanded=not courses):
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
                        st.session_state.flash = (
                            f"{report.course.name}: {report.questions} soru hazır "
                            f"({report.tokens} token).",
                            report.index.errors + report.errors,
                        )
                        st.rerun()  # yeni ders seçim kutusunda hemen görünsün
                    except ValueError as err:
                        st.error(str(err))
        if "flash" in st.session_state:
            message, warnings = st.session_state.pop("flash")
            st.success(message)
            for warning in warnings:
                st.warning(warning)


st.title("StudyPulse")
tab_today, tab_summary, tab_quiz = st.tabs(["Bugün", "Özet", "Kısa sınav"])


# --- Bugün: alev ve günlük test -----------------------------------------------------
with tab_today:
    if repo is None:
        st.info("Günlük test ve alev için soldan giriş yap ya da hesap oluştur.")
    elif course is None:
        st.info("Başlamak için soldan bir ders ekle: ders adı, sınav tarihi ve notların.")
    else:
        status = service.flame(repo, course, today)
        done_days = {r.day for r in repo.list_daily_results(course.id)}
        render_flame(status, course.streak_start, done_days, today)
        st.divider()

        key = f"daily-{course.id}-{today}"
        if key not in st.session_state:
            st.session_state[key] = service.daily_questions(repo, course)
        daily = st.session_state[key]
        result_key = f"{key}-result"

        if not daily:
            st.warning("Bu dersin soru bankası boş.")
        elif result_key in st.session_state:
            st.subheader("Sonuçlar")
            correct = render_results([s.question for s in daily], st.session_state[result_key])
            st.markdown(f"**{correct}/{len(daily)} doğru.** Yanlışların yarın tekrar gelecek.")
        else:
            st.subheader(f"Günün testi · {len(daily)} soru")
            choices = render_question_form(f"{key}-form", [s.question for s in daily])
            if choices is not None:
                if any(c is None for c in choices):
                    st.warning("Alevin yanması için bütün soruları cevapla.")
                else:
                    answers = [
                        Answer(s.id, c, c == s.question.correct_index)
                        for s, c in zip(daily, choices)
                    ]
                    service.submit_daily(repo, course, answers, today)
                    st.session_state[result_key] = choices
                    st.rerun()


# --- Özet ---------------------------------------------------------------------------
with tab_summary:
    uploads = st.file_uploader(
        "Özet için not yükle (PDF, TXT, MD · en fazla 10 MB)",
        type=["pdf", "txt", "md"],
        accept_multiple_files=True,
        key="summary_files",
    )
    st.caption("Kişisel veri (ad, numara, telefon) içeren dosya yüklemeyin.")
    if uploads and st.button("Notları işle"):
        with st.spinner("Notlar okunuyor ve dizinleniyor..."):
            report = service.add_files([(f.name, f.getvalue()) for f in uploads])
        for error in report.errors:
            st.warning(error)
        if report.chunks:
            st.success(f"{report.chunks} bölüm aranabilir hâle geldi.")

    if not service.has_notes:
        st.info(
            "Özet için önce not yükleyip **Notları işle**'ye bas. "
            "Bu oturumda ders oluşturduysan notların zaten hazır."
        )
    else:
        topic = st.text_input(
            "Konu (boş bırakırsan bütün notların özeti çıkar)",
            placeholder="ör. sanallaştırma türleri",
        )
        if st.button("Özet çıkar", type="primary"):
            try:
                with st.spinner("Özet hazırlanıyor..."):
                    result, hits = service.summarize(topic)
                # Sonuç oturumda saklanır; sayfa yenilenince model tekrar çağrılmaz.
                st.session_state.last_summary = (result, len(hits))
            except NotEnoughContextError as err:
                st.warning(str(err))
            except StructuredOutputError:
                st.error("Model geçerli bir özet üretemedi. Biraz sonra tekrar dene.")

        if "last_summary" in st.session_state:
            result, hit_count = st.session_state.last_summary
            summary = result.value
            with st.container(border=True):
                st.markdown(f"#### {html.escape(summary.title)}")
                # Model çıktısı HTML olarak basılmadan önce kaçışlanır (XSS savunması).
                for point in summary.points:
                    sources = " ".join(
                        f'<span class="sp-src">{html.escape(s.file)} · s. {s.page}</span>'
                        for s in point.sources
                    )
                    extra = (
                        '<div class="sp-extra"><span class="sp-tag">Daha anlaşılır anlatım '
                        f"· notlarda yok</span><br>{html.escape(point.explanation)}</div>"
                        if point.explanation
                        else ""
                    )
                    st.markdown(
                        f'<div class="sp-point">{html.escape(point.text)}<br>{sources}{extra}</div>',
                        unsafe_allow_html=True,
                    )
                st.markdown(
                    f'<p class="sp-muted">{hit_count} not bölümü kullanıldı · '
                    f"{result.total_tokens} token · {len(result.calls)} model çağrısı</p>",
                    unsafe_allow_html=True,
                )
            st.download_button(
                "PDF olarak indir",
                data=summary_to_pdf(summary),
                file_name="studypulse-ozet.pdf",
                mime="application/pdf",
            )


# --- Kısa sınav: konuya göre 10 soru -------------------------------------------------
with tab_quiz:
    if not service.has_notes:
        st.info(
            "Konuya göre sınav için önce **Özet** sekmesinden not yükle "
            "ya da soldan ders oluştur."
        )
    else:
        quiz_topic = st.text_input(
            "Hangi konudan sorulsun? (boş = bütün notlar)",
            placeholder="ör. Faraday yasası",
            key="quiz_topic",
        )
        if st.button("10 soruluk sınav hazırla", type="primary"):
            try:
                with st.spinner("Sorular hazırlanıyor..."):
                    st.session_state.topic_quiz = service.topic_quiz(quiz_topic)
                st.session_state.pop("topic_quiz_result", None)
                st.session_state.topic_quiz_n = st.session_state.get("topic_quiz_n", 0) + 1
            except NotEnoughContextError as err:
                st.warning(str(err))
            except StructuredOutputError:
                st.error("Model geçerli sorular üretemedi. Biraz sonra tekrar dene.")

        if "topic_quiz" in st.session_state:
            quiz = st.session_state.topic_quiz.value
            if "topic_quiz_result" in st.session_state:
                correct = render_results(quiz.questions, st.session_state.topic_quiz_result)
                st.markdown(f"**{correct}/{len(quiz.questions)} doğru.**")
            else:
                choices = render_question_form(
                    f"topic-{st.session_state.topic_quiz_n}", quiz.questions
                )
                if choices is not None:
                    st.session_state.topic_quiz_result = choices
                    st.rerun()
