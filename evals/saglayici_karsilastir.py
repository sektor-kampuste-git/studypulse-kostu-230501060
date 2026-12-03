"""İki sağlayıcının eval sonuçlarını görev görev karşılaştırır ve yönlendirme önerir.

Önce aynı eval seti iki sağlayıcıda ayrı ayrı koşulur (yedeğe geçiş kapalı):
    python evals/run_evals.py --saglayici=ana
    python evals/run_evals.py --saglayici=yedek
Sonra:
    python evals/saglayici_karsilastir.py            # en son iki dosya
    python evals/saglayici_karsilastir.py A.json B.json

Karar kuralı (görev başına, şeffaf):
    1. Geçme oranı yüksek olan kazanır.
    2. Fark en fazla 1 vakaysa (eşit sayılır) ortalama süresi kısa olan kazanır.
Ölçülmeyen görevler (plan, doğrulama) ana sağlayıcıda kalır. Çıktının son satırı .env'e
yazılacak ``LLM_ROUTES`` değeridir. Sonuç: evals/sonuclar/karsilastirma_<tarih>.json
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

RESULTS = Path(__file__).with_name("sonuclar")
TASK_OF = {"asistan": "asistan", "sinav": "sinav", "ozet": "ozet", "kart": "kart",
           "cornell": "cornell", "harita": "harita", "ingilizce": "ingilizce"}


def by_task(result: dict) -> dict[str, dict]:
    """Vakaları görevlere göre toplar: geçen, toplam, ortalama süre, token."""
    stats: dict[str, dict] = {}
    for r in result["sonuclar"]:
        name = TASK_OF.get(r["tur"].split("_")[0])
        if name is None:
            continue
        s = stats.setdefault(name, {"gecen": 0, "toplam": 0, "sure": 0.0, "token": 0})
        s["gecen"] += bool(r["gecti"])
        s["toplam"] += 1
        s["sure"] += r["sure_sn"]
        s["token"] += r["token_girdi"] + r["token_cikti"]
    for s in stats.values():
        s["ort_sure"] = round(s["sure"] / s["toplam"], 1)
    return stats


def decide(a: dict, b: dict) -> tuple[str, str]:
    """(kazanan "ana"/"yedek", gerekçe)."""
    if abs(a["gecen"] - b["gecen"]) > 1:
        return ("ana", "daha çok vaka geçti") if a["gecen"] > b["gecen"] else ("yedek", "daha çok vaka geçti")
    if a["ort_sure"] <= b["ort_sure"]:
        return "ana", "geçme oranı denk, daha hızlı"
    return "yedek", "geçme oranı denk, daha hızlı"


def main(paths: list[str]) -> int:
    if len(paths) == 2:
        ana, yedek = (json.loads(Path(p).read_text(encoding="utf-8")) for p in paths)
    else:
        try:
            ana = json.loads(sorted(RESULTS.glob("*_ana.json"))[-1].read_text(encoding="utf-8"))
            yedek = json.loads(sorted(RESULTS.glob("*_yedek.json"))[-1].read_text(encoding="utf-8"))
        except IndexError:
            raise SystemExit("Önce: run_evals.py --saglayici=ana ve --saglayici=yedek") from None
    sa, sb = by_task(ana), by_task(yedek)
    print(f"Ana: {ana['model']} · Yedek: {yedek['model']}\n")
    print("| Görev | Ana geçen | Ana ort. sn | Yedek geçen | Yedek ort. sn | Seçim | Gerekçe |")
    print("|---|---|---|---|---|---|---|")
    decisions = {}
    for name in TASK_OF.values():
        if name not in sa or name not in sb:
            continue
        a, b = sa[name], sb[name]
        winner, why = decide(a, b)
        decisions[name] = {"secim": winner, "gerekce": why, "ana": a, "yedek": b}
        model = ana["model"] if winner == "ana" else yedek["model"]
        print(f"| {name} | {a['gecen']}/{a['toplam']} | {a['ort_sure']} | {b['gecen']}/{b['toplam']} | "
              f"{b['ort_sure']} | {model} | {why} |")
    routes = ",".join(f"{n}=yedek" for n, d in decisions.items() if d["secim"] == "yedek")
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / f"karsilastirma_{date.today().isoformat()}.json"
    out.write_text(json.dumps({"ana": ana["model"], "yedek": yedek["model"], "gorevler": decisions,
                               "LLM_ROUTES": routes}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nÖlçülmeyen görevler (plan, doğrulama) ana sağlayıcıda kalır.")
    print(f"Sonuç: {out}\n\n.env için:\nLLM_ROUTES={routes}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
