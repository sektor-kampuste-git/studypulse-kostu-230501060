"""Yerel izleri tablo olarak gösterir (Hafta 8 ``iz_goster.py`` karşılığı).

Kullanım (proje kökünden):
    python scripts/iz_goster.py            # bugünün izleri
    python scripts/iz_goster.py --gun 2026-12-04 --son 30
    python scripts/iz_goster.py --ayrinti  # her işlemin model çağrıları da

İzler ``izler/<tarih>.jsonl`` dosyalarındadır (``TRACE_DIR`` ile değiştirilebilir, repoya girmez).
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import date
from pathlib import Path


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--gun", default=date.today().isoformat())
    p.add_argument("--son", type=int, default=20)
    p.add_argument("--ayrinti", action="store_true")
    a = p.parse_args()
    path = Path(os.getenv("TRACE_DIR", "izler")) / f"{a.gun}.jsonl"
    if not path.exists():
        print(f"İz yok: {path}. Uygulamayı çalıştırıp bir işlem yapın.")
        return 1
    traces = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"{'saat':8} {'işlem':10} {'çağrı':>5} {'token':>7} {'süre sn':>7} {'USD':>9}  hata / girdi")
    for t in traces[-a.son:]:
        print(f"{t['started'][11:19]:8} {t['name']:10} {len(t['spans']):5} {t['tokens']:7} "
              f"{t['ms'] / 1000:7.1f} {t['cost_usd']:9.5f}  {t['error'] or t['user_input'][:40]}")
        if a.ayrinti:
            for s in t["spans"]:
                print(f"{'':19}└ {s['model']:24} prompt {s['prompt_version']} girdi {s['input_tokens']:5} "
                      f"çıktı {s['output_tokens']:5} {s['ms']:6} ms {s['error'] or ''}")
                if s.get("retry_reason"):
                    print(f"{'':21}↳ yeniden deneme nedeni: {s['retry_reason']}")
    n = len(traces)
    print(f"\n{n} işlem · toplam {sum(t['tokens'] for t in traces):,} token · ${sum(t['cost_usd'] for t in traces):.4f}"
          f" · hata {sum(1 for t in traces if t['error'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
