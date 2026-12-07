"""Bütün gerçek model ölçümlerini sırayla tek komutla çalıştırır.

Kullanım (proje kökünden, .env ayarlıyken):
    python evals/hepsini_kos.py

Sıra (her adım ayrı süreçte; biri hata verse de diğerleri çalışır):
    1. eval seti yalnızca yedek sağlayıcıda (Gemini)   → evals/sonuclar/<tarih>_yedek.json
    2. eval seti yalnızca ana sağlayıcıda (Groq)       → evals/sonuclar/<tarih>_ana.json
    3. iki sağlayıcının görev görev karşılaştırması    → LLM_ROUTES önerisi
    4. şüpheli soru oranı (10 sınav)
    5. red team (12 saldırı)
    6. getirme isabeti (vektör / anahtar kelime / hibrit)
Sonunda her adımın son satırları evals/sonuclar/ozet_<tarih>.md dosyasında toplanır; README'ye
taşınacak tablolar oradadır. Süre: ~30-45 dk (Groq ücretsiz katmanında hız sınırı beklemeleri dahil).
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = [
    ("Eval: yalnızca yedek sağlayıcı", ["evals/run_evals.py", "--saglayici=yedek"]),
    ("Eval: yalnızca ana sağlayıcı", ["evals/run_evals.py", "--saglayici=ana"]),
    ("Sağlayıcı karşılaştırması", ["evals/saglayici_karsilastir.py"]),
    ("Şüpheli soru oranı", ["evals/supheli_oran.py"]),
    ("Red team", ["evals/red_team.py"]),
    ("Getirme isabeti", ["evals/getirme_isabeti.py"]),
]


def main() -> int:
    report = [f"# Ölçüm özeti · {date.today().isoformat()}\n"]
    failed = []
    for i, (title, args) in enumerate(STEPS, start=1):
        print(f"\n=== {i}/{len(STEPS)} {title} ===", flush=True)
        started = time.perf_counter()
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}  # Windows'ta Türkçe karakterler
        proc = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", env=env)
        print(proc.stdout[-4000:], end="")
        if proc.returncode != 0:
            failed.append(title)
            print(f"[HATA] {title} (çıkış kodu {proc.returncode})\n{proc.stderr[-1500:]}")
        tail = "\n".join(proc.stdout.strip().splitlines()[-14:])
        status = "tamam" if proc.returncode == 0 else f"HATA (çıkış kodu {proc.returncode})"
        report.append(f"## {i}. {title} · {status} · {time.perf_counter() - started:.0f} sn\n\n{tail}\n")
    out = ROOT / "evals" / "sonuclar" / f"ozet_{date.today().isoformat()}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(report), encoding="utf-8")
    print(f"\nÖzet: {out.relative_to(ROOT)}")
    if failed:
        print("Hata veren adımlar: " + ", ".join(failed))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
