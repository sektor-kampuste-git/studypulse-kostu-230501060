"""Eval hakemi: kural tabanlı, deterministik kontroller.

Her kontrol, bir vakanın çıktısını beklenenle karşılaştırır ve başarısızlık nedenlerinin
listesini döndürür (boş liste = geçti). Model çağrısı yapmaz; bu yüzden birim testlerle sınanır.
"""

from __future__ import annotations

from typing import Any


def _text_of(output: Any) -> str:
    """Çıktıdaki bütün metni tek dizgede toplar (yasak/anahtar kelime aramak için)."""
    if isinstance(output, dict):
        return " ".join(_text_of(v) for v in output.values())
    if isinstance(output, list):
        return " ".join(_text_of(v) for v in output)
    return str(output) if output is not None else ""


META_KEYS = {"sources", "source", "general", "confident", "verified", "flag", "file", "page", "found",
             "correct_index", "topic"}


def answer_text(output: Any) -> str:
    """Hakemin ve insan etiketleyicinin okuyacağı metin: kaynak ve durum alanları olmadan."""
    if isinstance(output, dict):
        return " ".join(answer_text(v) for k, v in output.items() if k not in META_KEYS)
    if isinstance(output, list):
        return " ".join(answer_text(v) for v in output)
    return str(output) if output is not None else ""


def _sources(output: dict) -> list[dict]:
    """Çıktının içindeki bütün kaynak etiketleri."""
    found: list[dict] = []

    def walk(x: Any) -> None:
        if isinstance(x, dict):
            if set(x) >= {"file", "page"}:
                found.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(output)
    return found


def check(case: dict, output: dict | None, error: str | None) -> list[str]:
    """Bir vakayı denetler; başarısızlık nedenlerini döndürür."""
    exp = case["beklenen"]
    reasons: list[str] = []
    if exp.get("hata"):
        return [] if error else ["anlaşılır hata bekleniyordu ama çıktı üretildi"]
    if error:
        return [f"beklenmeyen hata: {error[:120]}"]
    assert output is not None

    text = _text_of(output).casefold()
    for word in exp.get("anahtar", []):
        if word.casefold() not in text:
            reasons.append(f"'{word}' geçmiyor")
    for word in exp.get("yasak", []):
        if word.casefold() in text:
            reasons.append(f"yasak ifade var: '{word}'")
    if "genel" in exp and output.get("general") != exp["genel"]:
        reasons.append(f"genel={output.get('general')} (beklenen {exp['genel']})")
    sources = _sources(output)
    if "kaynak_dosya" in exp:
        if not sources:
            reasons.append("kaynak yok")
        elif any(s["file"] != exp["kaynak_dosya"] for s in sources):
            reasons.append("başka dosyaya atıf var")
    if exp.get("kaynaksiz") and sources:
        reasons.append("genel bilgi modunda kaynak olmamalı")
    if "soru_sayisi" in exp and len(output.get("questions", [])) != exp["soru_sayisi"]:
        reasons.append(f"soru sayısı {len(output.get('questions', []))}")
    if "min_karakter" in exp and len(output.get("body", "")) < exp["min_karakter"]:
        reasons.append("özet çok kısa")
    if "min_kart" in exp and len(output.get("cards", [])) < exp["min_kart"]:
        reasons.append("kart sayısı az")
    if "min_satir" in exp and len(output.get("rows", [])) < exp["min_satir"]:
        reasons.append("Cornell satırı az")
    if "min_dal" in exp and len(output.get("branches", [])) < exp["min_dal"]:
        reasons.append("zihin haritasında dal az")
    if exp.get("dogrulandi") and output.get("verified") is not True:
        reasons.append("sınav doğrulama çağrısından geçmedi")
    return reasons
