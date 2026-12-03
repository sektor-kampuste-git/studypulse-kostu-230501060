"""Arayüz duman testi: sayfalar hatasız açılıyor mu? (Streamlit AppTest, ağ yok.)

Bu test, 3 Aralık'taki form anahtarı çakışması gibi yalnızca ekran çalışınca
görülen hataları CI'da yakalamak için eklendi.
"""

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

ENV = {
    "LLM_BASE_URL": "https://example.invalid/v1",
    "LLM_API_KEY": "sk-test",
    "LLM_MODEL": "test-model",
}


@pytest.fixture
def app(monkeypatch):
    for key in ("SUPABASE_URL", "SUPABASE_KEY"):
        monkeypatch.delenv(key, raising=False)
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)
    at = AppTest.from_file("../app.py", default_timeout=30)
    at.run()
    return at


def test_landing_page_renders_without_errors(app):
    assert not app.exception
    assert any(b.label == "Girişsiz dene" for b in app.button)


def test_guest_mode_opens_home_with_panels(app):
    next(b for b in app.button if b.label == "Girişsiz dene").click().run()
    assert not app.exception
    text = " ".join(m.value for m in app.markdown) + " ".join(m.value for m in app.sidebar.markdown)
    assert "ne çalışıyoruz" in text
    assert "Ders programı" in text and "Sınav takvimi" in text
    assert "Materyallerim" in text and "İNGİLİZCE" in text
    assert app.sidebar.expander[0].label.startswith("Kitaplığım")


def test_every_menu_page_opens_without_errors(app):
    next(b for b in app.button if b.label == "Girişsiz dene").click().run()
    for label in ["Asistan", "Zayıf konularım", "Belgesiz çalış (genel bilgi)"]:
        next(b for b in app.sidebar.button if b.label == label).click().run()
        assert not app.exception, label
    next(b for b in app.sidebar.button if b.label.startswith("Bugünün 10 sorusu")).click().run()
    assert not app.exception


def test_new_study_method_buttons_and_pomodoro(app):
    next(b for b in app.button if b.label == "Girişsiz dene").click().run()
    labels = {b.label for b in app.button}
    assert {"Cornell notu", "Zihin haritası", "Özet hazırla", "Sınav hazırla"} <= labels
    text = " ".join(m.value for m in app.sidebar.markdown)
    assert "POMODORO" in text
