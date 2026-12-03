"""StudyPulse arayüzü.

Bu dosya yalnızca ekranı çizer; bütün iş mantığı ``studypulse.service.StudyService``
içindedir. Çalıştırmak için: ``streamlit run app.py``
"""

import html
import sys
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent / "src"))

from studypulse.config import ConfigError, Settings  # noqa: E402
from studypulse.features.export import summary_to_pdf  # noqa: E402
from studypulse.features.summary import NotEnoughContextError  # noqa: E402
from studypulse.llm import StructuredOutputError  # noqa: E402
from studypulse.llm.openai_compat import OpenAICompatibleClient  # noqa: E402
from studypulse.rag import OpenAICompatibleEmbedder  # noqa: E402
from studypulse.service import StudyService  # noqa: E402

load_dotenv()
st.set_page_config(page_title="StudyPulse", layout="wide")

st.markdown(
    """
    <style>
      .block-container {max-width: 1100px; padding-top: 2.5rem;}
      .sp-point {padding: .65rem 0; border-bottom: 1px solid #E7E0D6;}
      .sp-src {display:inline-block; margin-top:.3rem; padding:.05rem .5rem;
               border:1px solid #D6CCBE; border-radius:3px; font-size:.78rem;
               color:#6B5E4F; font-family: ui-monospace, monospace;}
      .sp-muted {color:#7A7068; font-size:.85rem;}
      .sp-extra {margin-top:.5rem; padding:.45rem .7rem; background:#F0EBE3;
                 border-left:3px solid #C2410C; font-size:.92rem; color:#3F3A35;}
      .sp-tag {font-size:.72rem; letter-spacing:.03em; text-transform:uppercase; color:#9A4A1E;}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def _settings() -> Settings:
    return Settings.from_env()


def _service() -> StudyService:
    """Her tarayıcı oturumuna ayrı bir hizmet; notlar oturumlar arasında paylaşılmaz."""
    if "service" not in st.session_state:
        settings = _settings()
        st.session_state.service = StudyService(
            OpenAICompatibleClient(settings), OpenAICompatibleEmbedder(settings)
        )
    return st.session_state.service


st.title("StudyPulse")
st.markdown(
    '<p class="sp-muted">Ders notlarını yükle; hangi sayfadan geldiği belli özetler al.</p>',
    unsafe_allow_html=True,
)

try:
    service = _service()
except ConfigError as err:
    st.error(f"Ayarlar eksik: {err}. `.env.example` dosyasını `.env` olarak kopyalayın.")
    st.stop()

left, right = st.columns([1, 2], gap="large")

with left:
    st.subheader("Notlar")
    uploads = st.file_uploader(
        "PDF, TXT veya MD (dosya başına en fazla 10 MB)",
        type=["pdf", "txt", "md"],
        accept_multiple_files=True,
    )
    st.caption("Kişisel veri (ad, numara, telefon) içeren dosya yüklemeyin.")
    if st.button("Notları işle", disabled=not uploads):
        with st.spinner("Notlar okunuyor ve dizinleniyor..."):
            report = service.add_files([(f.name, f.getvalue()) for f in uploads])
        for name, pages in report.files.items():
            st.write(f"**{name}** — {pages} sayfa")
        for error in report.errors:
            st.warning(error)
        if report.chunks:
            st.success(f"{report.chunks} bölüm aranabilir hâle geldi.")

with right:
    st.subheader("Özet")
    if not service.has_notes:
        st.info("Özet çıkarmak için önce soldan not yükleyip **Notları işle**'ye bas.")
    else:
        topic = st.text_input(
            "Konu (boş bırakırsan bütün notların özeti çıkar)",
            placeholder="ör. sanallaştırma türleri",
        )
        if st.button("Özet çıkar", type="primary"):
            try:
                with st.spinner("Özet hazırlanıyor..."):
                    result, hits = service.summarize(topic)
            except NotEnoughContextError as err:
                st.warning(str(err))
            except StructuredOutputError:
                st.error("Model geçerli bir özet üretemedi. Biraz sonra tekrar dene.")
            else:
                # Sonuç oturumda saklanır: sayfa yenilendiğinde (ör. indirme tıklandığında)
                # model tekrar çağrılmaz, token harcanmaz.
                st.session_state.last_summary = (result, len(hits))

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
