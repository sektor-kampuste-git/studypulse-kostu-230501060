"""ROI: StudyPulse'ın aylık getirisi, maliyeti, geri ödeme süresi ve duyarlılığı.

Formül ders reposundaki ``week9/roi_hesapla.py`` ile aynıdır (şeffaf, tartışılabilir); token maliyeti
burada ``maliyet_hesapla.py``'den gelir (aynı fiyatlar ve kullanım varsayımları):
    tasarruf   = hazırlık isteği × (dakika_önce − dakika_sonra)/60 × saat değeri
    hata       = hazırlık isteği × hata_oranı × hata_maliyeti      (oran eval'dan gelir)
    maliyet    = token + hata + bakım + platform
    geri ödeme = kurulum / (tasarruf − maliyet)                    (ay)

Kullanım (proje kökünden):
    python scripts/roi_hesapla.py
    python scripts/roi_hesapla.py --hata-orani 0.2     # eval kötüleşirse?
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from maliyet_hesapla import monthly_cost  # noqa: E402


def compute(s: dict, error_rate: float | None = None) -> dict:
    rate = s["hata_orani"] if error_rate is None else error_rate
    requests = s["kullanici"] * s["ay_gun"] * s["gunluk_hazirlik_istegi_kisi_basi"]
    hours = requests * (s["dakika_once"] - s["dakika_sonra"]) / 60
    saving = hours * s["ogrenci_saat_degeri_usd"]
    token = monthly_cost(users=s["kullanici"])
    error = requests * rate * s["hata_maliyeti_usd"]
    upkeep = s["aylik_bakim_saat"] * s["bakim_saatlik_usd"]
    total = token + error + upkeep + s["aylik_platform_usd"]
    net = saving - total
    setup = s["kurulum_saat"] * s["kurulum_saatlik_usd"]
    return {"istek": requests, "saat": hours, "tasarruf": saving, "token": token, "hata": error, "bakim": upkeep,
            "platform": s["aylik_platform_usd"], "maliyet": total, "net": net, "kurulum": setup,
            "geri_odeme_ay": setup / net if net > 0 else None, "hata_orani": rate}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--senaryo", default=str(ROOT / "docs" / "roi_senaryo.json"))
    p.add_argument("--hata-orani", type=float)
    a = p.parse_args()
    s = json.loads(Path(a.senaryo).read_text(encoding="utf-8"))
    r = compute(s, a.hata_orani)
    usd = lambda x: f"${x:,.0f}"  # noqa: E731
    print(f"# {s['ad']}\n\nHazırlık isteği/ay: {r['istek']:,.0f} · hata oranı %{100 * r['hata_orani']:.0f}\n")
    print("| Kalem | Aylık USD |\n|---|---:|")
    print(f"| **Tasarruf** ({r['saat']:,.0f} öğrenci saati) | **{usd(r['tasarruf'])}** |")
    print(f"| Token (model + gömme) | −{usd(r['token'])} |")
    print(f"| Hata maliyeti | −{usd(r['hata'])} |")
    print(f"| Bakım | −{usd(r['bakim'])} |")
    print(f"| Platform | −{usd(r['platform'])} |")
    print(f"| **Net** | **{usd(r['net'])}** |")
    payback = f"{r['geri_odeme_ay']:.2f} ay" if r["geri_odeme_ay"] else "geri ödemez"
    print(f"\nKurulum {usd(r['kurulum'])} · geri ödeme: {payback}")
    print("\nDuyarlılık (hata oranı → net):",
          " · ".join(f"%{int(100 * e)}: {usd(compute(s, e)['net'])}" for e in (0.05, 0.10, 0.20, 0.40)))
    print("Başa baş için gereken en az öğrenci saat değeri: "
          f"${(r['maliyet'] / r['saat']):.2f}/saat")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
