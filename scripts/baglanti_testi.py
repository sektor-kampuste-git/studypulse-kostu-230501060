"""Sağlayıcı bağlantısını tek komutla dener; iki sağlayıcıyı karşılaştırmak için de kullanılır.

Kullanım (proje kökünden):
    python scripts/baglanti_testi.py                          # .env (ör. Gemini)
    python scripts/baglanti_testi.py --env .env.groq          # başka ayar dosyası (ör. Groq)
    python scripts/baglanti_testi.py --env .env.groq --sinav  # + 10 soruluk sınav, süre ölçümü

1. Ayar dosyasını okur (anahtarı ekrana yazmaz).
2. Sağlayıcının modellerini listeler; ``LLM_MODEL`` için buradan seçim yapılır.
3. Seçili modele kısa bir Türkçe soru sorar ve harcanan token sayısını gösterir.
4. ``--sinav`` verilirse uygulamadaki gerçek kodla (şema + kurallar + doğrulama çağrısı)
   genel bilgiden 10 soruluk sınav üretir: süre, çağrı sayısı ve token yazılır. İki sağlayıcının
   aynı kodla çalıştığının ve hızlarının kanıtıdır (README → "İki sağlayıcı").

``.env.*`` dosyaları ``.gitignore``'dadır; anahtar repoya girmez.
"""

import argparse
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from studypulse.config import ConfigError, Settings  # noqa: E402
from studypulse.llm.openai_compat import OpenAICompatibleClient  # noqa: E402


def quiz_benchmark(client: OpenAICompatibleClient) -> int:
    """Uygulamanın sınav kodunu bu sağlayıcıyla çalıştırır ve süreyi ölçer."""
    from studypulse.service import StudyService
    from studypulse.tracing import TracingClient

    class NoEmbed:  # genel bilgi modu gömme kullanmaz
        def embed(self, texts):
            raise RuntimeError("gömme gerekmiyor")

    tracer = TracingClient(client)
    service = StudyService(tracer, NoEmbed())
    service.use_general()
    started = time.perf_counter()
    try:
        with tracer.trace("sinav-taslak"):
            draft, context = service.draft_quiz("Fotosentez")
        draft_s = time.perf_counter() - started
        with tracer.trace("dogrulama"):
            quiz = service.check_quiz(draft, context).value
    except Exception as err:
        print(f"[HATA] Sınav üretilemedi: {type(err).__name__}: {err}")
        return 1
    total = time.perf_counter() - started
    flagged = sum(q.flag is not None for q in quiz.questions)
    print(f"Sınav    : {len(quiz.questions)} soru · taslak {draft_s:.1f} sn (öğrencinin beklediği) · "
          f"doğrulama dahil {total:.1f} sn · şüpheli {flagged} · doğrulandı={quiz.verified}")
    print(f"İz       : {tracer.last.summary()} (yalnızca doğrulama)")
    return 0


def main() -> int:
    """Bağlantıyı dener; başarılıysa 0, değilse 1 döndürür."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", default=".env", help="ayar dosyası (varsayılan .env)")
    parser.add_argument("--sinav", action="store_true", help="10 soruluk sınav üretip süreyi ölç")
    args = parser.parse_args()
    env_file = ROOT / args.env
    if not env_file.exists():
        print(f"[HATA] {args.env} bulunamadı.")
        return 1
    load_dotenv(env_file, override=True)
    try:
        settings = Settings.from_env()
    except ConfigError as err:
        print(f"[HATA] {err}")
        return 1

    print(f"Ayarlar  : {args.env}")
    print(f"Sağlayıcı: {settings.llm_base_url}")
    print(f"Model    : {settings.llm_model}")

    client = OpenAICompatibleClient(settings)
    try:
        names = sorted(m.id for m in client._client.models.list())
        preferred = [n for n in names if "flash" in n or "gpt-oss" in n] or names
        print("Modeller :", ", ".join(preferred[:15]) or "(liste boş)")
    except Exception as err:  # bazı sağlayıcılar model listesini vermez
        print(f"[UYARI] Model listesi alınamadı: {type(err).__name__}")

    try:
        started = time.perf_counter()
        reply = client.complete([{"role": "user", "content": "Tek cümleyle: bulut bilişim nedir?"}])
    except Exception as err:
        print(f"[HATA] Model çağrısı başarısız: {type(err).__name__}: {err}")
        return 1

    print(f"Cevap    : {reply.text.strip() or '(boş cevap — LLM_MAX_TOKENS değerini artırın)'}")
    print(f"Token    : {reply.input_tokens} girdi + {reply.output_tokens} çıktı · "
          f"{time.perf_counter() - started:.1f} sn")
    return quiz_benchmark(client) if args.sinav else 0


if __name__ == "__main__":
    raise SystemExit(main())
