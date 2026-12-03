"""Şüpheli soru oranı: 10 sınav üretimi, her biri doğrulama çağrısıyla denetlenir.

Hocanın 5 numaralı proje fikrindeki eval ölçütü ("10 üretimde şüpheli soru oranı").
Derlemdeki iki ders notundan 8, genel bilgiden 2 sınav (10'ar soru) üretilir; doğrulayıcının
şüpheli bulduğu soru sayısı toplam doğrulanan soruya bölünür.

Kullanım (proje kökünden, .env ayarlıyken):
    python evals/supheli_oran.py

Çıktı: evals/sonuclar/supheli_<YYYY-MM-DD>.json ve README'ye kopyalanacak Markdown satırı.
Not: doğrulayıcı da bir modeldir; şüpheli bulunan soruların bir kısmını elle okuyup
"gerçekten hatalı mı?" diye işaretlemek ölçümün kendisini denetler (JSON'daki "elle" alanı).
"""

from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_evals import CORPUS, RESULTS, build_service  # noqa: E402

from studypulse.config import Settings  # noqa: E402
from studypulse.features.verify import suspicious_rate  # noqa: E402
from studypulse.storage import InMemoryRepository  # noqa: E402

RUNS = [  # (belge ya da None = genel bilgi, konu)
    ("elektromanyetizma.md", "Manyetik akı"),
    ("elektromanyetizma.md", "Faraday yasası"),
    ("elektromanyetizma.md", "Lenz yasası"),
    ("elektromanyetizma.md", ""),
    ("bulut_bilisim.md", "Hizmet modelleri"),
    ("bulut_bilisim.md", "Sanallaştırma"),
    ("bulut_bilisim.md", "Ölçeklendirme"),
    ("bulut_bilisim.md", ""),
    (None, "Fotosentez"),
    (None, "Osmanlı Devleti'nin kuruluşu"),
]


def main() -> int:
    load_dotenv(ROOT / ".env")
    settings = Settings.from_env()
    service, counter = build_service(settings)
    repo = InMemoryRepository()
    service.add_documents(repo, [(f.name, f.read_bytes()) for f in sorted(CORPUS.glob("*.md"))])
    docs = {d.file: d for d in service.documents(repo)}

    quizzes, rows = [], []
    for i, (doc, topic) in enumerate(RUNS, start=1):
        service.use_document(repo, docs[doc]) if doc else service.use_general()
        started = time.perf_counter()
        try:
            quiz = service.quiz(topic).value
        except Exception as err:  # bir üretimin hatası ölçümü durdurmasın
            rows.append({"no": i, "belge": doc, "konu": topic, "hata": f"{type(err).__name__}: {err}"})
            print(f"{i:2}. HATA {err}")
            continue
        quizzes.append(quiz)
        flagged = [{"soru": q.question, "gerekce": q.flag, "elle": None} for q in quiz.questions if q.flag]
        rows.append({
            "no": i, "belge": doc, "konu": topic or "(bütün belge)", "dogrulandi": quiz.verified,
            "soru": len(quiz.questions), "supheli": len(flagged), "supheli_sorular": flagged,
            "sure_sn": round(time.perf_counter() - started, 1),
        })
        print(f"{i:2}. {doc or 'genel':22} {topic or '(bütün belge)':30} şüpheli {len(flagged)}/{len(quiz.questions)}"
              + ("" if quiz.verified else "  (doğrulanamadı)"))

    flagged, checked = suspicious_rate(quizzes)
    summary = {
        "tarih": date.today().isoformat(), "model": settings.llm_model, "uretim": len(RUNS),
        "dogrulanan_uretim": sum(1 for q in quizzes if q.verified), "dogrulanan_soru": checked,
        "supheli_soru": flagged, "oran": round(flagged / checked, 3) if checked else None,
        "model_cagrisi": counter.calls, "token_girdi": counter.tokens_in, "token_cikti": counter.tokens_out,
        "uretimler": rows,
    }
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / f"supheli_{summary['tarih']}.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    rate = f"%{100 * flagged / checked:.1f}" if checked else "-"
    print("\n| Tarih | Model | Üretim (doğrulanan) | Doğrulanan soru | Şüpheli | Oran |\n|---|---|---|---|---|---|")
    print(f"| {summary['tarih']} | {settings.llm_model} | {len(RUNS)} ({summary['dogrulanan_uretim']}) | "
          f"{checked} | {flagged} | {rate} |")
    print(f"\nSonuç dosyası: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
