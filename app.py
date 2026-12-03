"""StudyPulse arayüz giriş noktası.

Bu dosya yalnızca arayüzü çizer; iş mantığı ``src/studypulse`` altındadır.
Çalıştırmak için: ``streamlit run app.py``
"""

import sys
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent / "src"))

from studypulse.config import ConfigError, Settings  # noqa: E402

load_dotenv()

st.set_page_config(page_title="StudyPulse", layout="wide")

st.title("StudyPulse")
st.caption("Ders notlarını yükle; kaynağıyla özet, kısa sınav ve çalışma planı al.")

try:
    settings = Settings.from_env()
    st.success(f"Model bağlantı ayarları hazır: {settings.llm_model}")
except ConfigError as err:
    st.error(f"Ayarlar eksik: {err}. `.env.example` dosyasını `.env` olarak kopyalayın.")
