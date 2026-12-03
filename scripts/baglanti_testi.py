"""Sağlayıcı bağlantısını tek komutla dener.

Kullanım:  python scripts/baglanti_testi.py

1. ``.env`` dosyasındaki ayarları okur (anahtarı ekrana yazmaz).
2. Sağlayıcının sunduğu "flash" modellerini listeler; ``LLM_MODEL`` için buradan seçim yapılır.
3. Seçili modele kısa bir Türkçe soru sorar ve harcanan token sayısını gösterir.
"""

import sys
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from studypulse.config import ConfigError, Settings  # noqa: E402
from studypulse.llm.openai_compat import OpenAICompatibleClient  # noqa: E402


def main() -> int:
    """Bağlantıyı dener; başarılıysa 0, değilse 1 döndürür."""
    load_dotenv()
    try:
        settings = Settings.from_env()
    except ConfigError as err:
        print(f"[HATA] {err}")
        return 1

    print(f"Sağlayıcı: {settings.llm_base_url}")
    print(f"Model    : {settings.llm_model}")

    client = OpenAICompatibleClient(settings)
    try:
        names = sorted(m.id for m in client._client.models.list() if "flash" in m.id)
        print("Kullanılabilir flash modelleri:", ", ".join(names[:15]) or "(liste boş)")
    except Exception as err:  # bazı sağlayıcılar model listesini vermez
        print(f"[UYARI] Model listesi alınamadı: {type(err).__name__}")

    try:
        reply = client.complete(
            [{"role": "user", "content": "Tek cümleyle: bulut bilişim nedir?"}]
        )
    except Exception as err:
        print(f"[HATA] Model çağrısı başarısız: {type(err).__name__}: {err}")
        return 1

    print(f"Cevap    : {reply.text.strip() or '(boş cevap — LLM_MAX_TOKENS değerini artırın)'}")
    print(f"Token    : {reply.input_tokens} girdi + {reply.output_tokens} çıktı")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
