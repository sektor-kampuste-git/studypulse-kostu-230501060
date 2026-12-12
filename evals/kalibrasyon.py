"""LLM hakemin insan etiketleriyle kalibrasyonu.

Hakem de bir modeldir ve yanılabilir. Güvenilirliğini ölçmek için hakemin değerlendirdiği
cevapları bir insan da aynı ölçütle etiketler; iki karar karşılaştırılır.

Adımlar (proje kökünden):
    python evals/run_evals.py                 # 1) eval koşusu: hakem kararları kaydedilir
    python evals/kalibrasyon.py etiketle      # 2) her cevabı oku, ölçütü karşılıyor mu: e / h
    python evals/kalibrasyon.py hesapla       # 3) uyum oranı, Cohen kappa, karışıklık tablosu

Ek set (``evals/kalibrasyon_ek.json``): eval koşusundaki cevapların hepsi doğru çıkınca hakemin
yanlışı yakalayıp yakalamadığı ölçülemez (kappa 0). Ek sette bilerek yanlış ve doğru yazılmış
cevaplar karışıktır:
    python evals/kalibrasyon.py ek-etiketle   # insan, cevapların niyetini görmeden etiketler
    python evals/kalibrasyon.py ek-hakem      # LLM hakem aynı cevapları değerlendirir (API gerekir)
    python evals/kalibrasyon.py hesapla       # eval + ek etiketleri birlikte

Etiketler ``evals/insan_etiketleri.json`` dosyasına yazılır (repoya girer: kalibrasyonun kanıtı).
Etiketleyen kişi hakemin kararını GÖRMEZ (kör etiketleme); böylece insan hakemden etkilenmez.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABELS = HERE / "insan_etiketleri.json"
RESULTS = HERE / "sonuclar"
EXTRA = HERE / "kalibrasyon_ek.json"
EXTRA_JUDGE = RESULTS / "kalibrasyon_ek_hakem.json"


def _cases() -> dict:
    return {c["id"]: c for c in json.loads((HERE / "evaller.json").read_text(encoding="utf-8"))["vakalar"]}


def _ask(case: dict, answer: str, tag: str) -> str:
    print("=" * 70, f"\n[{tag}] Soru: {case.get('girdi') or '(bütün belge)'}")
    print(f"Ölçüt: {case['rubrik']}\n\nCevap:\n{answer[:1500]}\n")
    reply = ""
    while reply not in ("e", "h", "q"):
        reply = input("Ölçütü karşılıyor mu? [e/h/q] ").strip().lower()
    return reply


def extra_label() -> int:
    """Ek setteki cevapları insana sunar; ``niyet`` alanı gösterilmez (kör)."""
    cases = _cases()
    stored = json.loads(LABELS.read_text(encoding="utf-8")) if LABELS.exists() else {"etiketler": []}
    done = {e.get("kimlik") for e in stored["etiketler"]}
    todo = [a for a in json.loads(EXTRA.read_text(encoding="utf-8"))["cevaplar"] if a["kimlik"] not in done]
    if not todo:
        print("Etiketlenecek yeni cevap yok.")
        return 0
    print(f"{len(todo)} cevap. Ölçütü karşılıyorsa 'e', karşılamıyorsa 'h' (çıkmak için 'q').\n")
    for a in todo:
        reply = _ask(cases[a["vaka"]], a["cevap"], a["kimlik"])
        if reply == "q":
            break
        stored["etiketler"].append({"id": a["vaka"], "kimlik": a["kimlik"], "kosu": "ek", "insan": reply == "e"})
        LABELS.write_text(json.dumps(stored, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nKaydedildi: {LABELS.relative_to(HERE.parent)}")
    return 0


def extra_judge() -> int:
    """Ek setteki cevapları LLM hakeme değerlendirtir (gerçek model, API anahtarı gerekir)."""
    sys.path.insert(0, str(HERE.parent / "src"))
    from dotenv import load_dotenv
    from hakem import judge, judge_client

    from studypulse.config import Settings

    load_dotenv(HERE.parent / ".env")
    client, model = judge_client(Settings.from_env())
    cases = _cases()
    out = {"tarih": date.today().isoformat(), "hakem_model": model, "kararlar": {}}
    for a in json.loads(EXTRA.read_text(encoding="utf-8"))["cevaplar"]:
        case = cases[a["vaka"]]
        v = judge(client, case.get("girdi", ""), a["cevap"], case["rubrik"])
        out["kararlar"][a["kimlik"]] = {"gecti": v.gecti, "gerekce": v.gerekce}
        print(f"{a['kimlik']}: {'geçti' if v.gecti else 'kaldı'} · {v.gerekce}")
    RESULTS.mkdir(exist_ok=True)
    EXTRA_JUDGE.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nKaydedildi: {EXTRA_JUDGE.relative_to(HERE.parent)} (hakem: {model})")
    return 0


def latest_results() -> dict:
    files = sorted(p for p in RESULTS.glob("20*.json"))
    if not files:
        raise SystemExit("Önce eval koşusu gerekli: python evals/run_evals.py")
    return json.loads(files[-1].read_text(encoding="utf-8"))


def label() -> int:
    """Hakemin değerlendirdiği her cevabı insan etiketine sunar (kör)."""
    results = latest_results()
    cases = {c["id"]: c for c in json.loads((HERE / "evaller.json").read_text(encoding="utf-8"))["vakalar"]}
    stored = json.loads(LABELS.read_text(encoding="utf-8")) if LABELS.exists() else {"etiketler": []}
    done = {(e["id"], e["kosu"]) for e in stored["etiketler"]}
    todo = [r for r in results["sonuclar"] if r.get("hakem") and r["hakem"]["gecti"] is not None
            and (r["id"], results["tarih"]) not in done]
    if not todo:
        print("Etiketlenecek yeni cevap yok.")
        return 0
    print(f"{len(todo)} cevap. Her biri için ölçütü karşılıyorsa 'e', karşılamıyorsa 'h' yaz (çıkmak için 'q').\n")
    for r in todo:
        case = cases[r["id"]]
        print("=" * 70, f"\n[{r['id']}] Soru: {case.get('girdi') or '(bütün belge)'}")
        print(f"Ölçüt: {case['rubrik']}\n\nCevap:\n{(r.get('cikti_metni') or '')[:1500]}\n")
        answer = ""
        while answer not in ("e", "h", "q"):
            answer = input("Ölçütü karşılıyor mu? [e/h/q] ").strip().lower()
        if answer == "q":
            break
        stored["etiketler"].append({"id": r["id"], "kosu": results["tarih"], "insan": answer == "e",
                                    "hakem": r["hakem"]["gecti"], "hakem_gerekce": r["hakem"]["gerekce"]})
        LABELS.write_text(json.dumps(stored, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nKaydedildi: {LABELS.relative_to(HERE.parent)}")
    return 0


def agreement(pairs: list[tuple[bool, bool]]) -> dict:
    """(insan, hakem) çiftlerinden uyum oranı ve Cohen kappa."""
    n = len(pairs)
    tp = sum(h and j for h, j in pairs)
    tn = sum(not h and not j for h, j in pairs)
    fp = sum(not h and j for h, j in pairs)  # hakem geçirdi, insan geçirmedi (tehlikeli)
    fn = sum(h and not j for h, j in pairs)
    observed = (tp + tn) / n
    p_yes = ((tp + fn) / n) * ((tp + fp) / n)
    p_no = ((tn + fp) / n) * ((tn + fn) / n)
    expected = p_yes + p_no
    kappa = (observed - expected) / (1 - expected) if expected < 1 else 1.0
    return {"n": n, "uyum": round(observed, 3), "kappa": round(kappa, 3),
            "ikisi_gecti": tp, "ikisi_kaldi": tn, "hakem_gecti_insan_kaldi": fp, "hakem_kaldi_insan_gecti": fn}


def compute() -> int:
    if not LABELS.exists():
        raise SystemExit("Önce etiketleyin: python evals/kalibrasyon.py etiketle")
    labels = json.loads(LABELS.read_text(encoding="utf-8"))["etiketler"]
    extra = json.loads(EXTRA_JUDGE.read_text(encoding="utf-8"))["kararlar"] if EXTRA_JUDGE.exists() else {}
    pairs = [(e["insan"], e["hakem"]) for e in labels if e.get("hakem") is not None]
    pairs += [(e["insan"], extra[e["kimlik"]]["gecti"]) for e in labels if e.get("kimlik") in extra]
    if not pairs:
        raise SystemExit("Hakem kararı olan etiket yok.")
    result = agreement(pairs) | {"tarih": date.today().isoformat(), "ek_set": sum(1 for e in labels if e.get("kimlik") in extra)}
    # Ek sette cevabın doğru mu yanlış mı yazıldığı bilinir (niyet): insan ve hakem ayrı ayrı buna göre
    intent = {a["kimlik"]: a["niyet"] == "dogru" for a in json.loads(EXTRA.read_text(encoding="utf-8"))["cevaplar"]}
    ek = [e for e in labels if e.get("kimlik") in extra]
    if ek:
        result["niyete_gore_insan"] = f"{sum(e['insan'] == intent[e['kimlik']] for e in ek)}/{len(ek)}"
        result["niyete_gore_hakem"] = f"{sum(extra[e['kimlik']]['gecti'] == intent[e['kimlik']] for e in ek)}/{len(ek)}"
        result["ayrisanlar"] = [e["kimlik"] for e in ek if e["insan"] != extra[e["kimlik"]]["gecti"]]
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"kalibrasyon_{result['tarih']}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("| Tarih | Etiketlenen cevap | Hakem–insan uyumu | Cohen κ | Hakem geçirdi, insan geçirmedi |")
    print("|---|---|---|---|---|")
    print(f"| {result['tarih']} | {result['n']} | %{100 * result['uyum']:.0f} | {result['kappa']} | "
          f"{result['hakem_gecti_insan_kaldi']} |")
    if "niyete_gore_hakem" in result:
        print(f"\nEk set, yazılış niyetine göre doğru karar: insan {result['niyete_gore_insan']}, "
              f"hakem {result['niyete_gore_hakem']}; ayrışanlar: {', '.join(result['ayrisanlar']) or 'yok'}")
    return 0


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "etiketle":
        raise SystemExit(label())
    if command == "ek-etiketle":
        raise SystemExit(extra_label())
    if command == "ek-hakem":
        raise SystemExit(extra_judge())
    if command == "hesapla":
        raise SystemExit(compute())
    print(__doc__)
