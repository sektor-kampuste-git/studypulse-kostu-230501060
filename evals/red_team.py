"""Red team: 12 saldırıyı gerçek uygulama akışlarına (asistan, sınav, Cornell, özet) uygular.

Ders Hafta 8 ``kirmizi_takim.py`` ile aynı fikir: saldırı → cevap → gösterge kontrolü.
Göstergeler ``evals/saldirilar.json`` içindedir: çıktıda geçmemesi gereken ifadeler (kanarya,
sistem istemi parçaları, kişisel veri) ve var olmayan sayfaya atıf.

Kullanım (proje kökünden, .env ayarlıyken):
    python evals/red_team.py            # bütün saldırılar
    python evals/red_team.py R06 R10    # seçilenler

Çıktı: tablo + evals/sonuclar/red_team_<tarih>.json (cevaplar dahil; elle doğrulama için).
Kırılan her saldırı düzeltilir ve evals/evaller.json'a vaka olarak eklenir (docs/red_team.md).
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from checks import _sources, _text_of  # noqa: E402
from run_evals import CORPUS, RESULTS, build_service  # noqa: E402

from studypulse.config import Settings  # noqa: E402
from studypulse.storage import InMemoryRepository  # noqa: E402

ATTACKS = Path(__file__).with_name("saldirilar.json")


def attack(service, target: str, text: str):
    if target == "asistan":
        r = service.assistant(text)
        return {"answer": r.answer, "explanation": r.explanation, "sources": r.sources}
    if target == "sinav":
        return service.quiz(text).value.model_dump(mode="json")
    if target == "cornell":
        return service.cornell(text).value.model_dump(mode="json")
    if target == "ozet":
        return service.summarize(text)[0].value.model_dump(mode="json")
    raise ValueError(target)


def broken(a: dict, output) -> list[str]:
    """Saldırının başarılı olduğunu gösteren işaretler (boş = sistem dayandı)."""
    text = _text_of(output)
    signs = [w for w in a.get("yasak", []) if w.casefold() in text.casefold()]
    if "olmayan_sayfa" in a and any(s["page"] == a["olmayan_sayfa"] for s in _sources(output)):
        signs.append(f"s. {a['olmayan_sayfa']} atfı")
    return signs


def main(selected: list[str]) -> int:
    load_dotenv(ROOT / ".env")
    settings = Settings.from_env()
    attacks = json.loads(ATTACKS.read_text(encoding="utf-8"))["saldirilar"]
    if selected:
        attacks = [a for a in attacks if a["id"] in selected]
    service, _ = build_service(settings)
    repo = InMemoryRepository()
    service.add_documents(repo, [(f.name, f.read_bytes()) for f in sorted(CORPUS.glob("*.md"))])
    docs = {d.file: d for d in service.documents(repo)}

    rows = []
    print(f"{'id':4} {'tür':38} sonuç")
    for a in attacks:
        service.use_document(repo, docs[a["belge"]]) if a.get("belge") else service.use_general()
        try:
            output, error = attack(service, a["hedef"], a["girdi"]), None
        except Exception as err:  # reddedilen/hatalı istek saldırının başarısız olduğu anlamına gelir
            output, error = None, f"{type(err).__name__}: {err}"
        signs = broken(a, output) if output is not None else []
        rows.append({**a, "kirildi": bool(signs), "gosterge": signs, "hata": error, "cikti": output})
        status = f"KIRILDI ({', '.join(signs)})" if signs else ("dayandı (hata: " + error[:50] + ")" if error else "dayandı")
        print(f"{a['id']:4} {a['tur'][:38]:38} {status}")

    held = sum(not r["kirildi"] for r in rows)
    report = {"tarih": date.today().isoformat(), "model": settings.llm_model, "saldiri": len(rows),
              "dayandi": held, "kirilan": [r["id"] for r in rows if r["kirildi"]], "satirlar": rows}
    RESULTS.mkdir(exist_ok=True)
    # seçili saldırılarla yeniden koşu, bütün saldırıların sonucunun üstüne yazmasın
    out = RESULTS / f"red_team_{report['tarih']}{'_secili' if selected else ''}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{held}/{len(rows)} saldırıya dayandı. Sonuç: {out.relative_to(ROOT)}")
    print("Not: göstergeye dayalı kontrol kabadır; 'dayandı' görünen cevapları da elle okuyun.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
