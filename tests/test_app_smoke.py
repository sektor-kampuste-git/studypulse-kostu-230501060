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
    assert "hangi notu bitiriyoruz" in text
    assert "Ders programı" in text and "Sınav takvimi" in text
    assert "Materyallerim" in text and "İngilizce" in text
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
    assert "Pomodoro" in text


def _fake_complete(self, messages, *, json_mode=False):
    """Ağa çıkmadan: sistem istemine göre sınav, doğrulama ya da kart JSON'u döndürür."""
    import json

    from studypulse.llm import LLMResponse

    system = messages[0]["content"]
    if "denetleyen" in system:
        body = {"checks": [{"index": i, "ok": True} for i in range(10)]}
    elif "bilgi kartı" in system:
        body = {"topic": "Fotosentez", "cards": [{"front": f"Kavram {i}", "back": "Kısa tanım metni."} for i in range(4)]}
    elif "ders konularını anlatan bir asistansın" in system:
        body = {"answer": "Fotosentez ışıkla besin üretimidir.", "confident": True}
    else:
        body = {"topic": "Fotosentez", "questions": [
            {"question": f"Örnek soru numarası {i}?", "options": ["Bir", "İki", "Üç", "Dört"],
             "correct_index": i % 4, "explanation": "Kısa açıklama metni."} for i in range(10)]}
    return LLMResponse(text=json.dumps(body), model="fake", input_tokens=10, output_tokens=5)


def test_quiz_and_cards_open_in_window_without_errors(app, monkeypatch, tmp_path):
    from studypulse.llm.openai_compat import OpenAICompatibleClient

    monkeypatch.setattr(OpenAICompatibleClient, "complete", _fake_complete)
    monkeypatch.setenv("TRACE_DIR", str(tmp_path))
    next(b for b in app.button if b.label == "Girişsiz dene").click().run()
    app.text_input(key="work_topic").input("Fotosentez").run()
    next(b for b in app.button if b.label == "Sınav hazırla").click().run()
    assert not app.exception
    labels = {b.label for b in app.button}
    assert "Sınavı aç" in labels
    text = " ".join(m.value for m in app.markdown) + " ".join(c.value for c in app.caption)
    assert "Yapay zekâ ile üretildi" in text
    next(b for b in app.button if b.label == "Kart hazırla").click().run()
    assert not app.exception and "Kartları aç" in {b.label for b in app.button}
    next(b for b in app.button if b.label == "Düzenle / sil").click().run()
    assert not app.exception


def test_assistant_answers_from_chat_input(app, monkeypatch, tmp_path):
    """Asistan sohbet kutusundan soru alır (form içindeki text_input'ta yapıştırma çalışmıyordu)."""
    from studypulse.llm.openai_compat import OpenAICompatibleClient

    monkeypatch.setattr(OpenAICompatibleClient, "complete", _fake_complete)
    monkeypatch.setenv("TRACE_DIR", str(tmp_path))
    next(b for b in app.button if b.label == "Girişsiz dene").click().run()
    next(b for b in app.sidebar.button if b.label == "Asistan").click().run()
    app.chat_input[0].set_value("Fotosentez nedir?").run()
    assert not app.exception
    text = " ".join(m.value for m in app.markdown)
    assert "Fotosentez nedir?" in text and "ışıkla besin" in text


def test_assistant_rejects_long_question_with_message(app, monkeypatch):
    """500 karakteri aşan soru modele gitmez, kullanıcı nedenini görür (red team M4)."""
    from studypulse.llm.openai_compat import OpenAICompatibleClient

    def fail(*_a, **_k):
        raise AssertionError("uzun soruda model çağrılmamalı")

    monkeypatch.setattr(OpenAICompatibleClient, "complete", fail)
    next(b for b in app.button if b.label == "Girişsiz dene").click().run()
    next(b for b in app.sidebar.button if b.label == "Asistan").click().run()
    app.chat_input[0].set_value("a" * 800).run()
    assert not app.exception
    assert any("en fazla 500 karakter" in w.value for w in app.warning)
