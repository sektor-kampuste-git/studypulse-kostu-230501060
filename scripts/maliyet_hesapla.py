"""İstek başına ve aylık maliyet tahmini.

Kullanım:
    python scripts/maliyet_hesapla.py                      # varsayılan token ölçümleriyle
    python scripts/maliyet_hesapla.py evals/sonuclar/2026-12-07_ana.json evals/sonuclar/2026-12-07_yedek.json
        # eval ölçümleriyle: 1. dosya ana sağlayıcı (Groq), 2. dosya yedek (Gemini)

Fiyatlar (USD / 1M token, ücretli katman liste fiyatı, Aralık 2026):
    openai/gpt-oss-120b (Groq): girdi 0.15, çıktı 0.60   (ana model; Groq model sayfası)
    gemini-3.1-flash-lite     : girdi 0.25, çıktı 1.50   (yedek model; Google)
Her görev, canlıda gittiği sağlayıcının fiyatıyla hesaplanır: LLM_ROUTES'a göre kart ve Cornell
Gemini'de (YEDEK_TASKS), geri kalanı Groq'ta. Meşguliyette yedeğe geçen isteklerin payı ölçülmedi.
Gömme (embedding) fiyatı PRICE_EMBED ile ayrı verilir; doğrulanmadığı için varsayımdır.
Gemini ücretsiz katmanında gerçek ödeme 0'dır; bu tablo ücretli katmana geçildiğinde
ne kadar tutacağını gösterir.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PRICE_IN, PRICE_OUT = 0.15, 0.60  # ana model: Groq openai/gpt-oss-120b
FALLBACK_IN, FALLBACK_OUT = 0.25, 1.50  # yedek model: gemini-3.1-flash-lite
YEDEK_TASKS = {"kart", "cornell"}  # LLM_ROUTES=kart=yedek,cornell=yedek (7 Ara ölçümü)
PRICE_EMBED = 0.15  # varsayım: gömme modeli, USD / 1M token

# İstek başına token. sinav/ozet/kart/cornell/harita: Groq iz kaydından (3 Ara 2026, scripts/iz_goster.py);
# asistan/ingilizce: Gemini döneminden gözlem (Groq'ta henüz ölçülmedi). Eval sonucu verilirse ölçümle güncellenir.
REQUESTS = {
    "asistan": (2_200, 350),
    "sinav": (4_800, 2_700),  # üretim (~2.000 / ~2.000) + doğrulama çağrısı (~2.800 / ~650)
    "ozet": (2_000, 850),
    "kart": (1_800, 1_250),
    "ingilizce": (500, 2_400),
    "cornell": (1_100, 700),
    "harita": (950, 350),
}
# 1.000 aktif kullanıcı için bir kullanıcının günlük ortalama kullanımı (varsayım)
DAILY_USE = {"asistan": 3, "sinav": 0.5, "ozet": 0.3, "kart": 0.3, "ingilizce": 0.7, "cornell": 0.1, "harita": 0.1}
EMBED_TOKENS_PER_USER_MONTH = 60_000  # ayda ~2 PDF (her biri ~30 sayfa) yükleme
SHARED_DAILY = {"ingilizce": 4}  # kullanıcı sayısından bağımsız: seviye başına günde 1 üretim (önbellek)


def cost(tokens_in: float, tokens_out: float, task: str = "") -> float:
    """Tek isteğin USD maliyeti; ``task`` yedeğe yönlendirilen bir görevse yedek fiyatıyla."""
    if task in YEDEK_TASKS:
        return tokens_in / 1e6 * FALLBACK_IN + tokens_out / 1e6 * FALLBACK_OUT
    return tokens_in / 1e6 * PRICE_IN + tokens_out / 1e6 * PRICE_OUT


def from_eval(path: Path) -> dict[str, tuple[int, int]]:
    """Eval sonucundaki vaka türlerine göre ortalama token sayıları."""
    rows = json.loads(path.read_text(encoding="utf-8"))["sonuclar"]
    measured: dict[str, list[tuple[int, int]]] = {}
    for r in rows:
        key = r["tur"].split("_")[0]
        if r["token_girdi"] or r["token_cikti"]:
            measured.setdefault(key, []).append((r["token_girdi"], r["token_cikti"]))
    return {
        k: (round(sum(a for a, _ in v) / len(v)), round(sum(b for _, b in v) / len(v)))
        for k, v in measured.items()
    }


def monthly_cost(requests: dict | None = None, users: int = 1_000) -> float:
    """``users`` aktif kullanıcı için aylık model + gömme maliyeti (USD)."""
    requests = requests or REQUESTS
    per_user_day = sum(cost(*requests[k], k) * n for k, n in DAILY_USE.items() if k not in SHARED_DAILY)
    shared_day = sum(cost(*requests[k], k) * n for k, n in SHARED_DAILY.items())
    return ((per_user_day * users + shared_day) * 30
            + users * EMBED_TOKENS_PER_USER_MONTH / 1e6 * PRICE_EMBED)


def main(args: list[str]) -> None:
    requests = dict(REQUESTS)
    if args:
        requests.update(from_eval(Path(args[0])))
    if len(args) > 1:  # yedeğe yönlendirilen görevlerin tokenları yedek koşusundan
        backup = from_eval(Path(args[1]))
        requests.update({k: v for k, v in backup.items() if k in YEDEK_TASKS})
    print("| İstek | Girdi token | Çıktı token | İstek başına (USD) |\n|---|---|---|---|")
    for name, (tin, tout) in requests.items():
        where = "Gemini" if name in YEDEK_TASKS else "Groq"
        print(f"| {name} ({where}) | {tin:,} | {tout:,} | ${cost(tin, tout, name):.5f} |")

    per_user_day = sum(cost(*requests[k], k) * n for k, n in DAILY_USE.items() if k not in SHARED_DAILY)
    monthly = monthly_cost(requests)
    print(f"\nKullanıcı başına günlük (İngilizce hariç, o önbellekten): ${per_user_day:.4f}")
    print(f"1.000 kullanıcı / ay (gömme dahil): ${monthly:,.2f}")


if __name__ == "__main__":
    main(sys.argv[1:])
