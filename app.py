"""StudyPulse arayüzü.

Sol panel: Kitaplığım (PDF ve metinler), Asistan ve en altta İngilizce alevi.
Orta: seçili belge ve altında eylemler (özet, sınav, kart, plan) ya da asistan.
Sağ panel: haftalık ders programı ve sınav takvimi (her zaman görünür).

Bu dosya yalnızca ekranı çizer; iş mantığı ``studypulse.service.StudyService``,
veri erişimi ``studypulse.storage`` içindedir. Çalıştırmak için: ``streamlit run app.py``
"""

import hashlib
import html
import logging
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from studypulse.auth import AuthError, AuthService  # noqa: E402
from studypulse.config import ConfigError, Settings  # noqa: E402
from studypulse.features.english import LEVELS  # noqa: E402
from studypulse.features.export import (  # noqa: E402
    cornell_to_pdf, flashcards_to_pdf, mindmap_to_pdf, plan_to_pdf, quiz_to_pdf, summary_to_pdf,
)
from studypulse.features.summary import NotEnoughContextError  # noqa: E402
from studypulse.llm import ProviderError, StructuredOutputError  # noqa: E402
from studypulse.llm.openai_compat import build_router  # noqa: E402
from studypulse.rag import OpenAICompatibleEmbedder  # noqa: E402
from studypulse.schemas import CornellNote, FlashcardSet, MindMap, Quiz, Summary  # noqa: E402
from studypulse.service import StudyService  # noqa: E402
from studypulse.storage import EXAM_KINDS, WEEKDAYS, InMemoryRepository, today_tr  # noqa: E402
from studypulse.storage.cache import CachingRepository  # noqa: E402
from studypulse.storage.supabase_repo import SupabaseRepository  # noqa: E402
from studypulse.tracing import TracingClient, trace_dir_from_env  # noqa: E402
from ui.components import (  # noqa: E402
    CSS,
    doc_tile,
    GENERAL_BANNER,
    course_color,
    legacy_summary_markdown,
    quiz_stepper,
    render_brand,
    render_chat,
    render_cornell,
    render_class,
    render_english_box,
    render_exam,
    render_flashcards,
    render_mind_map,
    render_plan,
    render_pomodoro,
    render_results,
    render_summary,
    render_weak_topics,
    verification_note,
)

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")  # token/süre/maliyet logu
st.set_page_config(page_title="StudyPulse", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)
ss = st.session_state
MODEL_ERRORS = (StructuredOutputError, NotEnoughContextError, ValueError, ProviderError)
MONTHS = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
          "Eylül", "Ekim", "Kasım", "Aralık")
AI_NOTICE = ("StudyPulse bir yapay zekâ asistanıdır. Yazdığın soru ve notlarının ilgili bölümleri, cevap "
             "üretmek için Groq (gpt-oss-120b) ve Google Gemini sunucularına (ABD) gönderilir. Ürettiği içerik "
             "hatalı olabilir; kaynak sayfayla karşılaştır. Notlandırma ya da resmî değerlendirme için kullanılmaz.")
# Türkçe gün kısaltmaları; ilk 3 harf "Pazartesi"yi "Paz" (Pazar) yapıyor, "Cuma/Cumartesi"yi ikisini de "Cum"
SHORT_DAYS = ("Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz")
HOURS = range(8, 20)  # haftalık tabloda 08:00–19:00 satırları
TABLE_DAYS = 6  # Pazartesi–Cumartesi


# --- Oturum nesneleri ------------------------------------------------------------
@st.cache_resource
def _settings() -> Settings:
    return Settings.from_env()


def _service(settings: Settings) -> StudyService:
    """Her tarayıcı oturumuna ayrı hizmet. Yedek model tanımlıysa birincil yoğunken ona geçilir."""
    if "service" not in ss:
        # görev bazlı yönlendirme + yedeğe geçiş; her işlem izlenir
        ss.tracer = TracingClient(build_router(settings), trace_dir_from_env())
        ss.service = StudyService(ss.tracer, OpenAICompatibleEmbedder(settings))
    return ss.service


@st.cache_resource
def _executor() -> ThreadPoolExecutor:
    """Arka plan işleri (sınav doğrulaması) için paylaşılan havuz."""
    return ThreadPoolExecutor(max_workers=4, thread_name_prefix="dogrulama")


def _auth(settings: Settings) -> AuthService | None:
    if not settings.database_enabled:
        return None
    if "auth_service" not in ss:
        ss.auth_service = AuthService(settings)
    return ss.auth_service


try:
    settings = _settings()
    service = _service(settings)
    ss_tracer = ss.tracer  # arka plan iş parçacığı session_state'e dokunmaz; nesneyi önceden alır
    auth = _auth(settings)
except (ConfigError, AuthError) as err:
    st.error(f"Ayarlar eksik: {err}. `.env.example` dosyasını `.env` olarak kopyalayın.")
    st.stop()

today = today_tr()
if auth and auth.user:
    # Okumalar oturumda önbelleğe alınır: tıklamalar veritabanı gecikmesi olmadan çizilir.
    if ss.get("repo_user") != auth.user.id:
        ss.repo = CachingRepository(SupabaseRepository(auth.client))
        ss.repo_user = auth.user.id
    repo = ss.repo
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
        if message:  # hiçbir bölüm eklenmediyse yalnızca uyarılar gösterilir
            st.success(message)
        for warning in warnings:
            st.warning(warning)


# --- Giriş sayfası ----------------------------------------------------------------
LANDING_SAMPLE = """
<div class="sp-sample">
  <div class="sp-sample-page">
    <div class="sp-sample-cue">Lenz yasası neden eksi işaretli?</div>
    <div class="sp-sample-note">İndüklenen akım, kendisini oluşturan
      <span class="sp-hl">akı değişimine karşı koyacak</span> yönde akar.
      <span class="sp-tag">faraday yasası.pdf, s. 11</span></div>
  </div>
  <div class="sp-sample-q">
    <div>Akı artarken indüklenen akımın manyetik alanı nasıl yönelir?</div>
    <div class="sp-sample-opt"><span class="sp-ok">B</span> Akı artışına karşı yönde</div>
    <div class="sp-sample-opt dim">A&nbsp; Akıyla aynı yönde</div>
  </div>
</div>"""


def landing() -> None:
    """Giriş yapılmamışken: kısa tanıtım, giriş formu ve girişsiz deneme."""
    render_brand()
    left, right = st.columns([1.3, 1], gap="large")
    with left:
        st.markdown(
            '<div class="sp-h1">Hocanın PDF\'i, senin çalışma defterin.</div>'
            '<div class="sp-small" style="max-width:56ch">Notunu yükle; özet, sınav, bilgi kartı, Cornell notu '
            "ve zihin haritası o nottan, hangi sayfadan geldiği yazılı olarak hazırlanır. Sınavı çözünce "
            "hangi konuda zayıf olduğunu görürsün.</div>"
            + LANDING_SAMPLE,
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
                adult = mode == "Giriş yap" or st.checkbox("18 yaşından büyüğüm (StudyPulse 18 yaş altına açık değildir)")
                if st.form_submit_button(mode, type="primary"):
                    try:
                        if not adult:
                            raise AuthError("Hesap oluşturmak için 18 yaşından büyük olmalısın.")
                        (auth.sign_in if mode == "Giriş yap" else auth.sign_up)(email, password)
                        st.rerun()
                    except AuthError as err:
                        st.error(str(err))
            st.caption("Yalnızca e-posta adresin saklanır. PDF dosyaların saklanmaz.")
        st.caption(AI_NOTICE)
        if st.button("Girişsiz dene", width="stretch"):
            ss.guest = True
            st.rerun()
        st.caption("Girişsiz modda her şey bu sekmede kalır; sayfa yenilenince silinir.")


if repo is None:
    landing()
    st.stop()


docs = service.documents(repo)
doc_keys = {f"{d.course_id}/{d.file}": d for d in docs}
doc = doc_keys.get(ss.get("doc_key"))  # seçili belge (yoksa genel bilgi)
course_names = {c.id: c.name for c in repo.list_courses()}
course_index = {c.id: i for i, c in enumerate(service.courses(repo))}
streak = service.streak(repo, today)


# --- Sol panel ---------------------------------------------------------------------
with st.sidebar:
    render_brand()
    up_col, text_col = st.columns(2)
    with up_col, st.popover("+ PDF yükle"):
        files = st.file_uploader("PDF, TXT veya MD (en fazla 10 MB)", type=["pdf", "txt", "md"],
                                 accept_multiple_files=True, key="lib_upload")
        if files and st.button("Kitaplığa ekle", type="primary"):
            try:
                with st.spinner("Belge işleniyor..."):
                    report = service.add_documents(repo, [(f.name, f.getvalue()) for f in files])
                first = next(iter(report.files), None)
                library_id = service.library(repo).id
                added = f"{report.chunks} bölüm kitaplığa eklendi." if report.chunks else ""
                ss.flash = (added, report.errors)
                go("work", doc_key=f"{library_id}/{first}" if first else ss.get("doc_key"))
            except ProviderError as err:
                st.warning(str(err))
        st.caption("PDF'in kendisi saklanmaz; metin parçaları ve arama vektörleri saklanır. Metin, işlenmek için "
                   "Groq ve Google Gemini'ye (ABD) gönderilir. Kişisel veri (TC kimlik no, telefon, başkalarının "
                   "bilgileri) içeren dosya yükleme.")
    with text_col, st.popover("+ Metin ekle"):
        with st.form("add_text", clear_on_submit=True):
            title = st.text_input("Başlık", max_chars=60, placeholder="ör. Hafta 5 notlarım")
            text = st.text_area("Metin", height=160, placeholder="Notunu ya da bir kaynaktan kopyaladığın metni yapıştır")
            if st.form_submit_button("Kaydet", type="primary"):
                try:
                    with st.spinner("Metin işleniyor..."):
                        service.add_text(repo, title, text)
                    library_id = service.library(repo).id
                    go("work", doc_key=f"{library_id}/{title.strip()}.txt")
                except MODEL_ERRORS as err:
                    st.warning(str(err))

    current_page = ss.get("page", "work")
    with st.expander(f"Kitaplığım ({len(docs)})", expanded=doc is not None or len(docs) <= 3):
        if not docs:
            st.caption("Henüz belge yok. **+ PDF yükle** ile başla.")
        for key, d in doc_keys.items():
            active = current_page == "work" and ss.get("doc_key") == key
            with st.container(key=f"{'navon' if active else 'nav'}_doc{hashlib.md5(key.encode()).hexdigest()[:10]}"):
                if st.button(f"{d.file}  ({d.pages} sf.)", key=f"doc-{key}", width="stretch"):
                    go("work", doc_key=key)

    st.markdown('<div class="sp-label">Çalış</div>', unsafe_allow_html=True)
    for page_key, label in [("work", "Belgesiz çalış (genel bilgi)"), ("assistant", "Asistan"),
                            ("report", "Zayıf konularım")]:
        active = current_page == page_key and (page_key != "work" or doc is None)
        with st.container(key=f"{'navon' if active else 'nav'}_{page_key}"):
            if st.button(label, key=f"navbtn-{page_key}", width="stretch"):
                go(page_key, doc_key=None) if page_key == "work" else go(page_key)

    st.markdown('<div class="sp-label">Pomodoro</div>', unsafe_allow_html=True)
    render_pomodoro()

    render_english_box(streak, today)
    ss.setdefault("eng_level", "B1")
    level = st.selectbox("Seviye", LEVELS, key="eng_level")
    with st.container(key="engbtn"):
        label = "Bugünün sonucu" if streak.done_today else f"Bugünün 10 sorusu · {level}"
        if st.button(label, key="eng-open", width="stretch"):
            go("english")

    st.divider()
    st.caption(AI_NOTICE)
    if auth and auth.user:
        st.caption(auth.user.email)
        if st.button("Çıkış yap"):
            auth.sign_out()
            ss.clear()
            st.rerun()
    elif st.button("Girişsiz moddan çık"):
        ss.clear()
        st.rerun()


def save(kind: str, title: str, payload: dict):
    """Çalışmayı kaydeder: belge seçiliyse onun dersine, değilse kitaplığa."""
    course_id = doc.course_id if doc else service.library(repo).id
    return repo.save_item(course_id, kind, title, payload)


# --- Çalışma alanı: belge + eylemler ---------------------------------------------------
OPEN_LABELS = {"summary": ("Özeti aç", "Özet"), "flashcards": ("Kartları aç", "Kartlar"),
               "mindmap": ("Haritayı aç", "Zihin haritası"), "cornell": ("Cornell notunu aç", "Cornell notu"),
               "plan": ("Planı aç", "Çalışma planı")}


def show_output() -> None:
    """Son hazırlanan çıktının kartı: her çıktı pencerede açılır, buradan yeniden açılabilir."""
    kind, data, n = ss.output
    if kind == "quiz":
        run = ss.get("quiz_runs", {}).get(data.get("run"))
        if run is None:  # eski oturumdan kalan çıktı
            return
        with st.container(border=True):
            st.markdown(f'<div class="sp-panel">{html.escape(run["title"])}</div>'
                        '<div class="sp-small">Sınav pencerede açıldı. Kapattıysan yeniden açabilirsin; '
                        "çözünce sonuç <b>Zayıf konularım</b>'a eklenir.</div>", unsafe_allow_html=True)
            if st.button("Sınavı aç", type="primary", key=f"open-{data['run']}"):
                quiz_dialog(data["run"])
        return
    if kind not in OPEN_LABELS or "item" not in data:  # eski oturumdan kalan çıktı
        return
    button, name = OPEN_LABELS[kind]
    with st.container(border=True):
        st.markdown(f'<div class="sp-panel">{html.escape(data["title"])}</div>'
                    f'<div class="sp-small">{name} pencerede açıldı; Materyallerim\'de de duruyor ve '
                    "pencereden PDF olarak indirilebilir.</div>", unsafe_allow_html=True)
        if st.button(button, type="primary", key=f"open-{data['item']}"):
            material_dialog(data["item"])


def record_once(run_key: str, quiz: Quiz, choices: list, doc_key: str | None, course_id: str | None = None) -> None:
    """Bir çözümü yalnızca bir kez kaydeder (sayfa yeniden çizilince tekrar yazılmaz)."""
    if not ss.get(f"recorded_{run_key}"):
        course_id = course_id or (doc.course_id if doc else service.library(repo).id)
        service.record_attempt(repo, course_id, quiz, choices, doc_key)
        ss[f"recorded_{run_key}"] = True


# --- Sınav: hemen göster, doğrulamayı arka planda yap ------------------------------------------
def _background_check(draft, context):
    """Arka plan iş parçacığında çalışır: st.* çağırmaz, kendi izini tutar."""
    with ss_tracer.trace("dogrulama"):
        return service.check_quiz(draft, context).value


def finish_quiz_run(key: str, wait: bool = False) -> None:
    """Doğrulama bittiyse sonucu sınava uygular ve sınavı Materyallerim'e kaydeder (bir kez)."""
    run = ss.quiz_runs[key]
    future = run.get("future")
    if future is None or run.get("item") or (not wait and not future.done()):
        return
    try:
        run["quiz"] = future.result(timeout=60)
    except Exception:  # doğrulama hiç bitmediyse sınav doğrulanmamış olarak kaydedilir
        logging.exception("Arka plan doğrulaması bitmedi")
        run["quiz"] = run["quiz"].model_copy(update={"verified": False})
    payload = {"quiz": run["quiz"].model_dump(mode="json"), "topic": run["topic"], "doc_key": run["doc_key"]}
    run["item"] = repo.save_item(run["course_id"], "quiz", run["title"], payload).id


def finish_pending_quizzes() -> None:
    """Pencere kapatılmış olsa da biten doğrulamaları kaydeder (her sayfa çiziminde)."""
    for key in list(ss.get("quiz_runs", {})):
        finish_quiz_run(key)


@st.dialog("Sınav", width="large")
def quiz_dialog(key: str) -> None:
    """NotebookLM'deki gibi pencerede, soru soru sınav. Doğrulama arka planda sürer."""
    run = ss.quiz_runs[key]
    finish_quiz_run(key)
    quiz: Quiz = run["quiz"]
    st.markdown(f'<div class="sp-panel">{html.escape(run["title"])}</div>', unsafe_allow_html=True)
    if all(q.source is None for q in quiz.questions):
        st.markdown(GENERAL_BANNER, unsafe_allow_html=True)
    if not run.get("item"):
        st.caption("Sorular sen çözerken arka planda ikinci bir kontrolden geçiyor.")
    else:
        st.markdown(verification_note(quiz), unsafe_allow_html=True)
    name = f"{key}_{run.get('round', 0)}"
    if run.get("item"):  # doğrulama bitip kaydedildiyse (şüpheli sorular işaretli) indirilebilir
        pdf_button(lambda: quiz_to_pdf(quiz, run["title"]), "sinav", key)
    choices = quiz_stepper(name, "Sınav", quiz.questions, scope="fragment")
    if choices is not None:
        if not run.get("item"):
            with st.spinner("Kontrol tamamlanıyor..."):
                finish_quiz_run(key, wait=True)
            quiz = run["quiz"]
            st.markdown(verification_note(quiz), unsafe_allow_html=True)
        record_once(name, quiz, choices, run["doc_key"], run["course_id"])
        correct = render_results(quiz.questions, choices)
        st.markdown(f"**{correct}/{len(quiz.questions)} doğru.** Sonucun **Zayıf konularım** raporuna eklendi.")
        if st.button("Yeniden çöz", key=f"again-{name}"):
            run["round"] = run.get("round", 0) + 1
            st.rerun(scope="fragment")


def run_action(action: str, topic: str, exam=None) -> None:
    """Seçilen eylemi çalıştırır ve çıktıyı oturuma koyar."""
    n = ss.get("output_n", 0) + 1
    label = doc.file if doc else (topic.strip() or "genel")
    with st.spinner("Hazırlanıyor..."), ss.tracer.trace(action, topic):
        if action == "summary":
            result, _ = service.summarize(topic)
            title = f"Özet: {result.value.title}"
            data = {"item": save("summary", title, result.value.model_dump(mode="json")).id, "title": title}
        elif action == "quiz":
            draft, context = service.draft_quiz(topic)
            key = f"quizrun_{n}_{id(draft)}"
            title = f"Sınav: {topic.strip() or label} · {len(draft.value.questions)} soru"
            ss.setdefault("quiz_runs", {})[key] = {
                "quiz": draft.value, "title": title, "topic": topic.strip() or label,
                "doc_key": ss.get("doc_key") if doc else None,
                "course_id": doc.course_id if doc else service.library(repo).id,
                "future": _executor().submit(_background_check, draft, context),
            }
            data = {"run": key}
        elif action == "flashcards":
            deck = service.flashcards(topic).value
            title = f"Kartlar: {deck.topic} · {len(deck.cards)}"
            data = {"item": save("flashcards", title, deck.model_dump(mode="json")).id, "title": title}
        elif action == "cornell":
            note = service.cornell(topic).value
            title = f"Cornell: {note.title}"
            data = {"item": save("cornell", title, note.model_dump(mode="json")).id, "title": title}
        elif action == "mindmap":
            mind_map = service.mind_map(topic).value
            title = f"Harita: {mind_map.center}"
            data = {"item": save("mindmap", title, mind_map.model_dump(mode="json")).id, "title": title}
        else:  # plan
            _, days = service.study_plan(repo, repo_course(doc.course_id), exam, today, [doc.file])
            days_json = [{"day": d.day.isoformat(), "review": d.review,
                          "topics": [t.model_dump(mode="json") for t in d.topics]} for d in days]
            title = f"Plan: {course_names.get(exam.course_id, '')} {exam.kind} · {doc.file}"
            data = {"item": save("plan", title, {"days": days_json}).id, "title": title}
    ss.output, ss.output_n = (action, data, n), n
    ss.output_trace = ss.tracer.last.summary()
    if action == "quiz":  # NotebookLM gibi: her çıktı kaydırılabilir pencerede açılır
        quiz_dialog(data["run"])
    elif action in ("summary", "flashcards", "mindmap", "cornell", "plan"):
        material_dialog(data["item"])


def repo_course(course_id: str):
    """Belgenin bağlı olduğu ders nesnesi."""
    return next(c for c in repo.list_courses() if c.id == course_id)


def library_cards(limit: int = 8) -> None:
    """Kitaplıktaki belgeler kart olarak: her belgenin kendi renkli baş harfi; tıklayınca açılır."""
    if not docs:
        st.markdown('<div class="sp-small">Kitaplığın boş. Soldan <b>+ PDF yükle</b> ile ilk notunu ekle; '
                    "özet, sınav ve kartlar o nottan, sayfa kaynağıyla hazırlanır.</div>", unsafe_allow_html=True)
        return
    items = list(doc_keys.items())[:limit]
    for start in range(0, len(items), 4):
        cols = st.columns(4)
        for col, (key, d) in zip(cols, items[start:start + 4]):
            with col, st.container(border=True):
                st.markdown(f'<div class="sp-doccard">{doc_tile(d.file)}<b>{html.escape(d.file)}</b>'
                            f'<span class="sp-small">{d.pages} sayfa</span></div>', unsafe_allow_html=True)
                if st.button("Çalış", key=f"card-{key}", width="stretch"):
                    go("work", doc_key=key)
    if len(doc_keys) > limit:
        st.caption(f"Kitaplığında {len(doc_keys)} belge var; hepsi soldaki Kitaplığım listesinde.")


def page_work() -> None:
    current = ss.get("doc_key") if doc else None
    if ss.get("output_doc") != current:  # belge değişince önceki çıktı gösterilmez
        ss.pop("output", None)
        ss.output_doc = current
    if doc is not None:
        service.use_document(repo, doc)
        head, delete = st.columns([6, 1], vertical_alignment="center")
        head.markdown(
            f'<div class="sp-docrow">{doc_tile(doc.file, 52)}<div><div class="sp-h1" style="margin:0">'
            f'{html.escape(doc.file)}</div><div class="sp-small">{doc.pages} sayfa. Çıktılar bu belgeye '
            "dayanır ve sayfa kaynağı gösterir.</div></div></div>",
            unsafe_allow_html=True,
        )
        with delete, st.popover("Sil"):
            st.write(f"**{doc.file}** ve bütün parçaları silinecek. Bu geri alınamaz.")
            if st.button("Evet, sil", type="primary"):
                service.delete_document(repo, doc)
                go("work", doc_key=None)
    else:
        service.use_general()
        st.markdown(
            f'<div class="sp-date">{WEEKDAYS[today.weekday()]}, {today.day} {MONTHS[today.month - 1]}</div>'
            '<div class="sp-h1">Bugün hangi notu bitiriyoruz?</div>',
            unsafe_allow_html=True,
        )
        library_cards()
        st.markdown('<div class="sp-label">Ya da belge seçmeden bir konu çalış</div>'
                    '<div class="sp-warn">Belgesiz çıktılar modelin genel bilgisine dayanır; '
                    "önemli bilgileri ders kaynağınla karşılaştır.</div>", unsafe_allow_html=True)

    pending = ss.pop("pending_action", None)  # "Zayıf konularım"dan gelen "bu konudan sınav"
    with st.container(border=True):
        topic = st.text_input(
            "Konu" + (" (isteğe bağlı)" if doc else ""),
            placeholder="ör. Lenz yasası" if doc is None else "Boş bırakırsan bütün belge",
            key="work_topic",
        )
        actions = [("summary", "Özet hazırla"), ("quiz", "Sınav hazırla"), ("flashcards", "Kart hazırla"),
                   ("cornell", "Cornell notu"), ("mindmap", "Zihin haritası"), ("plan", "Çalışma planı")]
        cols = st.columns(3) + st.columns(3)
        clicked = None
        for col, (key, label) in zip(cols, actions):
            needs_doc = key in ("summary", "plan")
            if col.button(label, key=f"act-{key}", type="primary" if key == "quiz" else "secondary",
                          width="stretch", disabled=needs_doc and doc is None):
                clicked = key
        if doc is None:
            st.caption("Özet ve çalışma planı için bir belge seçmelisin.")
        exam = None
        if doc is not None:
            exams = [e for e in repo.list_exams() if e.exam_date > today]
            if exams:
                exam = st.selectbox(
                    "Çalışma planı hangi sınav için?", exams,
                    format_func=lambda e: f"{course_names.get(e.course_id, '?')} · {e.kind} · {e.exam_date:%d.%m}",
                )
        clicked = clicked or pending
        if clicked == "plan" and exam is None:
            st.info("Plan için sağ paneldeki **Sınav takvimi**'ne bir sınav ekle.")
        elif clicked in ("quiz", "flashcards", "cornell", "mindmap") and doc is None and not topic.strip():
            st.info("Belge seçmeden çalışmak için yukarıya bir konu yaz.")
        elif clicked:
            try:
                run_action(clicked, topic, exam)
            except MODEL_ERRORS as err:
                st.warning(str(err) or "Hazırlanamadı, tekrar dene.")

    if "output" in ss:
        show_output()
        if ss.get("output_trace"):
            st.caption(f"Yapay zekâ ile üretildi · {ss.output_trace}")


# --- Asistan --------------------------------------------------------------------------
MAX_QUESTION_CHARS = 500  # features/chat.py ile aynı sınır: modele gidecek en uzun soru
QUESTION_INPUT_LIMIT = 20_000  # kutunun kabul ettiği; aşan kısmı yukarıdaki uyarı yakalar


def page_assistant() -> None:
    source = f"önce <b>{html.escape(doc.file)}</b> içinde arar, yoksa genel bilgiyle" if doc else "genel bilgiyle"
    st.markdown(f'<div class="sp-panel">Asistan</div><div class="sp-small">Her şeyi sorabilirsin. '
                f"Şu an {source} cevaplar.</div>", unsafe_allow_html=True)
    if doc:
        service.use_document(repo, doc)
    else:
        service.use_general()
    history = ss.setdefault("chat_history", [])
    render_chat(history)
    # Karakter sınırı kutuda değil burada denetlenir: Streamlit, sınırı aşan bir yapıştırmayı kırpmak
    # yerine tamamen yok sayıyordu ve kullanıcı nedenini göremiyordu (15 Ara, red team M4).
    question = st.chat_input("Bir şey sor… (en fazla 500 karakter)", max_chars=QUESTION_INPUT_LIMIT, key="ask_input")
    if question is not None and not question.strip():
        st.info("Önce bir soru yaz.")
    elif question and len(question.strip()) > MAX_QUESTION_CHARS:
        st.warning(f"Soru en fazla {MAX_QUESTION_CHARS} karakter olabilir; seninki {len(question.strip())} karakter. "
                   "Kısaltıp tekrar gönder ya da uzun metni + Metin ekle ile kitaplığa ekleyip ona sor.")
    elif question:
        try:
            with st.spinner("Düşünüyor..."), ss.tracer.trace("asistan", question):
                reply = service.assistant(question)
            note = "" if reply.confident else " (Bu cevaptan emin değilim; kontrol et.)"
            history.append({"q": question, "a": reply.answer + note, "explanation": reply.explanation,
                            "sources": reply.sources, "general": reply.general,
                            "meta": ss.tracer.last.summary()})
            st.rerun()
        except MODEL_ERRORS as err:
            st.warning(str(err) or "Cevap üretilemedi, tekrar dene.")
    if history and st.button("Sohbeti temizle"):
        ss.chat_history = []
        st.rerun()


# --- Zayıf konu raporu ------------------------------------------------------------
def page_report() -> None:
    st.markdown('<div class="sp-panel">Zayıf konularım</div><div class="sp-small">Çözdüğün bütün sınavlardan '
                "konu konu başarın. En zayıf konu en üstte. Kontrolde şüpheli bulunan sorular sayılmaz.</div>",
                unsafe_allow_html=True)
    stats = service.weak_topics(repo)
    if not stats:
        st.info("Henüz çözülmüş sınav yok. Bir belge seç, **Sınav hazırla** ile 10 soru çöz; sonuç burada görünür.")
        return
    weak = [s for s in stats if s.weak]
    attempts = sum(1 for i in repo.list_items() if i.kind == "attempt")
    total = sum(s.total for s in stats)
    correct = sum(s.correct for s in stats)
    c1, c2, c3 = st.columns(3)
    c1.metric("Çözülen sınav", attempts)
    c2.metric("Genel başarı", f"%{round(100 * correct / total)}")
    c3.metric("Zayıf konu", len(weak))
    with st.container(border=True):
        render_weak_topics(stats[:15])
    if weak:
        st.markdown('<div class="sp-label">Tekrar et</div>', unsafe_allow_html=True)
        for s in weak[:5]:
            if st.button(f"{s.topic} konusundan yeni sınav", key=f"weak-{s.topic}", width="stretch"):
                key = s.doc_key if s.doc_key in doc_keys else None
                go("work", doc_key=key, work_topic=s.topic, pending_action="quiz")


# --- İngilizce ---------------------------------------------------------------
def page_english() -> None:
    level = ss.get("eng_level", "B1")
    st.markdown(f'<div class="sp-panel">Günlük İngilizce · {level}</div>', unsafe_allow_html=True)
    st.caption("10 soru: 4 kelime, 4 dil bilgisi, 2 kısa okuma. Bitirince alevin yanar. "
               "Sorular modelin genel bilgisinden gelir; açıklamalar Türkçe.")
    key = f"eng_{today}_{level}"
    if key not in ss:
        if st.button("Soruları hazırla", type="primary"):
            try:
                with st.spinner("Sorular hazırlanıyor..."), ss.tracer.trace("ingilizce", level):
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


# --- Sağ panel: haftalık tablo ve sınav takvimi -----------------------------------------------
@st.dialog("Haftalık ders programı", width="large")
def timetable_dialog() -> None:
    """Gün × saat tablosu; hücreye ders adını yaz, boş bırakılan hücre ders yok demektir."""
    grid = service.timetable(repo)
    days = [WEEKDAYS[d] for d in range(TABLE_DAYS)]
    frame = pd.DataFrame(
        [[grid.get((d, h), "") for d in range(TABLE_DAYS)] for h in HOURS],
        index=[f"{h:02d}:00" for h in HOURS],
        columns=days,
    )
    st.caption("Hangi gün hangi saatte hangi dersin varsa hücreye yaz. İki saatlik ders için iki hücreyi doldur.")
    edited = st.data_editor(frame, key="timetable_editor",
                            column_config={d: st.column_config.TextColumn(d, max_chars=80) for d in days})
    if st.button("Kaydet", type="primary"):
        new_grid = {
            (d, h): edited.iloc[i, d] if isinstance(edited.iloc[i, d], str) else ""
            for i, h in enumerate(HOURS)
            for d in range(TABLE_DAYS)
        }
        count = service.save_timetable(repo, new_grid)
        ss.flash = (f"Program kaydedildi ({count} ders saati).", [])
        st.rerun()


def pdf_button(make, name: str, key: str) -> None:
    """Penceredeki materyalin PDF indirme düğmesi (model çağrısı yok, maliyet sıfır).

    ``make`` PDF'i üreten işlevdir; eski biçimli bir kayıt PDF'e çevrilemezse düğme gösterilmez,
    pencere yine açılır.
    """
    try:
        data = make()
    except Exception:  # noqa: BLE001 - eski kayıt biçimi; materyalin kendisi gösterilmeye devam eder
        return
    st.download_button("PDF olarak indir", data=data, file_name=f"studypulse-{name}.pdf",
                       mime="application/pdf", key=f"pdf-{name}-{key}")


@st.dialog("Materyal", width="large")
def material_dialog(item_id: str) -> None:
    """Kaydedilmiş özet, sınav, kart ya da planı pencere içinde açar."""
    item = next((i for i in repo.list_items() if i.id == item_id), None)
    if item is None:
        st.info("Kayıt bulunamadı.")
        return
    st.markdown(f'<div class="sp-panel">{html.escape(item.title)}</div>', unsafe_allow_html=True)
    if is_general(item):
        st.markdown(GENERAL_BANNER, unsafe_allow_html=True)
    if item.kind == "summary" and "points" in item.payload:  # eski biçim
        st.markdown(legacy_summary_markdown(item.payload))
    elif item.kind == "summary":
        summary = Summary.model_validate(item.payload)
        render_summary(summary)
        st.download_button("PDF olarak indir", data=summary_to_pdf(summary),
                           file_name="studypulse-ozet.pdf", mime="application/pdf")
    elif item.kind == "flashcards":
        render_flashcards(item.payload["cards"])
        pdf_button(lambda: flashcards_to_pdf(FlashcardSet.model_validate(item.payload)), "kartlar", item.id)
    elif item.kind == "plan":
        render_plan(item.payload["days"], today)
        pdf_button(lambda: plan_to_pdf(item.payload["days"], item.title), "plan", item.id)
    elif item.kind == "cornell":
        render_cornell(item.payload)
        st.download_button("PDF olarak indir", data=cornell_to_pdf(CornellNote.model_validate(item.payload)),
                           file_name="studypulse-cornell.pdf", mime="application/pdf")
    elif item.kind == "mindmap":
        mind_map = MindMap.model_validate(item.payload)
        render_mind_map(mind_map.model_dump(mode="json"), height=620)
        pdf_button(lambda: mindmap_to_pdf(mind_map), "zihin-haritasi", item.id)
    elif item.kind == "quiz":
        quiz = Quiz.model_validate(item.payload["quiz"])
        name = f"dlg_{item.id}_{ss.get(f'dlg_round_{item.id}', 0)}"
        st.markdown(verification_note(quiz), unsafe_allow_html=True)
        pdf_button(lambda: quiz_to_pdf(quiz, item.title), "sinav", item.id)
        choices = quiz_stepper(name, "Sınav", quiz.questions, scope="fragment")
        if choices is not None:
            record_once(name, quiz, choices, item.payload.get("doc_key"))
            correct = render_results(quiz.questions, choices)
            st.markdown(f"**{correct}/{len(quiz.questions)} doğru.**")
            if st.button("Yeniden çöz"):
                ss[f"dlg_round_{item.id}"] = ss.get(f"dlg_round_{item.id}", 0) + 1
                st.rerun(scope="fragment")


def is_general(item) -> bool:
    """Materyalin tamamı belgesiz (genel bilgi) mi? O zaman öğe öğe etiket yerine tek uyarı."""
    p = item.payload
    parts = {"quiz": lambda: p["quiz"]["questions"], "flashcards": lambda: p["cards"],
             "cornell": lambda: p["rows"], "mindmap": lambda: p["branches"]}
    try:
        return item.kind in parts and all(not x.get("source") for x in parts[item.kind]())
    except (KeyError, TypeError):
        return False


MATERIAL_GROUPS = [  # (tür, grup başlığı) — Materyallerim'de bu sırayla gösterilir
    ("summary", "Özetler"), ("quiz", "Sınavlar"), ("flashcards", "Bilgi kartları"),
    ("cornell", "Cornell notları"), ("mindmap", "Zihin haritaları"), ("plan", "Çalışma planları"),
]
TITLE_PREFIX = ("Özet: ", "Sınav: ", "Kartlar: ", "Cornell: ", "Harita: ", "Plan: ")


PANEL_LIMIT = 3  # bundan fazla materyali olan grup kendi içinde kaydırılır


def short_title(item) -> str:
    """Grup adı zaten türü söylediği için başlıktaki "Sınav: " gibi öneki atar."""
    title = item.title
    for prefix in TITLE_PREFIX:
        title = title.removeprefix(prefix)
    return title


def when(item) -> str:
    return f"{item.created_at[8:10]}.{item.created_at[5:7]} {item.created_at[11:16]}"


def material_groups() -> list[tuple[str, str, list]]:
    """(tür, başlık, kayıtlar); boş gruplar ve sınav çözüm kayıtları (attempt) hariç."""
    items = repo.list_items()
    groups = [(kind, label, [i for i in items if i.kind == kind]) for kind, label in MATERIAL_GROUPS]
    return [g for g in groups if g[2]]


@st.dialog("Materyallerim", width="large")
def materials_manager(start_kind: str | None = None) -> None:
    """Bütün materyaller türlerine göre sekmelerde; seçip toplu silme."""
    groups = material_groups()
    if not groups:
        st.caption("Materyal kalmadı.")
        return
    if start_kind:  # "tümünü gör"e basılan grubun sekmesi önde
        groups.sort(key=lambda g: g[0] != start_kind)
    st.caption("Silmek istediklerini seç. Açmak için pencereyi kapatıp sağdaki listeden tıkla.")
    tabs = st.tabs([f"{label} · {len(group)}" for _, label, group in groups])
    for tab, (kind, _, group) in zip(tabs, groups):
        with tab:
            a, b, _ = st.columns([1, 1, 3])
            if a.button("Tümünü seç", key=f"all-{kind}"):
                for item in group:
                    ss[f"sel-{item.id}"] = True
                st.rerun(scope="fragment")
            if b.button("Seçimi temizle", key=f"none-{kind}"):
                for item in group:
                    ss[f"sel-{item.id}"] = False
                st.rerun(scope="fragment")
            with st.container(height=360, border=False):
                for item in group:
                    st.checkbox(f"{short_title(item)}  ·  {when(item)}", key=f"sel-{item.id}")
    every = [i for _, _, group in groups for i in group]
    chosen = [i for i in every if ss.get(f"sel-{i.id}")]
    st.divider()
    if not chosen:
        st.caption("Seçili materyal yok.")
        return
    if not ss.get("confirm_delete"):
        if st.button(f"Seçilenleri sil ({len(chosen)})", type="primary"):
            ss.confirm_delete = True
            st.rerun(scope="fragment")
        return
    st.warning(f"{len(chosen)} materyal kalıcı olarak silinecek. Bu geri alınamaz. "
               "Sınav sonuçların Zayıf konularım raporunda kalır.")
    yes, no, _ = st.columns([1, 1, 3])
    if yes.button("Evet, sil", type="primary"):
        repo.delete_items([i.id for i in chosen])
        for i in chosen:
            ss.pop(f"sel-{i.id}", None)
        ss.confirm_delete = False
        ss.flash = (f"{len(chosen)} materyal silindi.", [])
        st.rerun()
    if no.button("Vazgeç"):
        ss.confirm_delete = False
        st.rerun(scope="fragment")


def materials_panel() -> None:
    """Hazırlanan materyaller türlerine göre gruplanır; her grupta en yeni 5 tanesi görünür,
    tıklanan pencerede açılır. Hepsini görmek ve silmek için yönetim penceresi."""
    with st.container(border=True):
        st.markdown('<div class="sp-panel">Materyallerim</div>', unsafe_allow_html=True)
        groups = material_groups()
        if not groups:
            st.caption("Hazırladığın özet, sınav, kart, Cornell notu ve zihin haritaları burada durur.")
            return
        for kind, label, group in groups:
            with st.expander(f"{label} ({len(group)})"):
                # 3'ten fazla materyal varsa her grup kendi içinde kaydırılır (sağda kaydırma çubuğu)
                height = 160 if len(group) > PANEL_LIMIT else "content"
                with st.container(height=height, border=False, key=f"matlist_{kind}"):
                    for item in group:
                        with st.container(key=f"nav_mat{item.id.replace('-', '')[:16]}"):
                            if st.button(short_title(item), key=f"mat-{item.id}",
                                         width="stretch", help=f"{item.title} · {when(item)}"):
                                material_dialog(item.id)
        if st.button("Düzenle / sil", key="mat-manage", width="stretch"):
            ss.confirm_delete = False
            materials_manager()


def right_panel() -> None:
    with st.container(border=True):
        head, edit = st.columns([3, 2], vertical_alignment="center")
        head.markdown('<div class="sp-panel">Ders programı</div>', unsafe_allow_html=True)
        if edit.button("Tablo", help="Haftalık tabloyu aç ve düzenle"):
            timetable_dialog()
        day = st.radio("Gün", range(TABLE_DAYS), index=min(today.weekday(), TABLE_DAYS - 1), horizontal=True,
                       format_func=lambda d: SHORT_DAYS[d], label_visibility="collapsed", key="sched_day")
        blocks = service.day_blocks(repo, day)
        if not blocks:
            st.caption("Bu gün ders yok. **Tablo** ile haftalık programını yaz.")
        for name, start, end in blocks:
            color_index = next((i for cid, i in course_index.items() if course_names.get(cid) == name), 0)
            render_class(name, course_color(color_index), f"{start:%H:%M}–{end:%H:%M}", "")

    with st.container(border=True):
        head, add = st.columns([3, 2], vertical_alignment="center")
        head.markdown('<div class="sp-panel">Sınav takvimi</div>', unsafe_allow_html=True)
        exams = [e for e in repo.list_exams() if e.exam_date >= today]
        with add, st.popover("+ Sınav"):
            with st.form("add_exam", clear_on_submit=True):
                name = st.text_input("Ders adı", max_chars=80, placeholder="ör. Fizik II")
                kind = st.selectbox("Tür", EXAM_KINDS)
                when = st.date_input("Tarih", value=today + timedelta(days=7), min_value=today, format="DD.MM.YYYY")
                if st.form_submit_button("Ekle", type="primary"):
                    try:
                        if not name.strip():
                            raise ValueError("Ders adını yaz.")
                        repo.add_exam(service.course_by_name(repo, name).id, kind, when)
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


# --- Yerleşim --------------------------------------------------------------------------
finish_pending_quizzes()
main, right = st.columns([2.7, 1], gap="large")
with right:
    materials_panel()
    right_panel()
with main:
    # Bildirimler her çalışmada var olan tek bir kabın içinde: bildirim olan bir çalışmadan sonra
    # (ör. PDF yüklendi) gelen uzun işlemde, sayfa öğeleri bir sıra kayıyor ve eski panel ikinci kez
    # görünüyordu (24 Ara, özet hazırlanırken çift "Konu" paneli).
    with st.container():
        flash_messages()
    page = {"work": page_work, "assistant": page_assistant, "english": page_english,
            "report": page_report}.get(
        ss.get("page", "work"), page_work
    )
    try:
        page()
    except ProviderError as err:  # sayfalarda yakalanmayan servis hataları
        st.warning(str(err))
    except Exception as err:  # son güvenlik ağı: kullanıcıya kod yığını gösterme, konsola yaz
        if type(err).__name__ in ("RerunException", "StopException"):
            raise  # st.rerun / st.stop akış kontrolüdür, hata değil
        logging.exception("Beklenmeyen hata")
        st.error("Beklenmeyen bir hata oldu. Sayfayı yenileyip tekrar dene.")
