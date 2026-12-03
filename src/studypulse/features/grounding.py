"""Belge + model bilgisi dengesi.

Belge seçiliyken çıktılar (özet maddeleri, sorular, kartlar) çoğunlukla belgeye dayanır ve
sayfa kaynağı gösterir; model konuyu daha iyi anlatmak için kendi bilgisinden örnek,
uygulama ve bağlam da ekleyebilir. Belgeye dayanmayan öğe kaynaksız bırakılır ve arayüzde
"kontrol et" etiketiyle gösterilir. Bu modül oranı ve atıfların doğruluğunu kodla denetler.
"""

from __future__ import annotations

from collections.abc import Iterable

from studypulse.schemas import SourceRef

MIN_GROUNDED = 0.6  # öğelerin en az %60'ı belgeye dayanmalı

ENRICH_RULES = """Belge (<notlar>) konunun ÇERÇEVESİDİR:
   - Öğelerin çoğu (en az %60) belgedeki bilgiye dayansın ve kaynak (dosya, sayfa) göstersin.
   - Konuyu daha iyi öğretmek için kendi bilginle örnek, uygulama, bağlam veya sık yapılan
     hatalar ekleyebilirsin; belgede OLMAYAN bilgiye dayanan öğede kaynağı boş bırak.
   - Belgeyle çelişen ya da emin olmadığın bilgiyi ekleme."""


def check_grounding(items: Iterable[list[SourceRef]], allowed: set[tuple[str, int]]) -> str | None:
    """Her öğenin kaynak listesini denetler: atıflar gerçek mi, belgeye dayanma oranı yeterli mi?

    Args:
        items: Öğe başına kaynak listesi (boş liste = model bilgisi).
        allowed: Modele verilen (dosya, sayfa) çiftleri.
    """
    items = list(items)
    invalid = sorted(
        {f"{s.file} s. {s.page}" for refs in items for s in refs if (s.file, s.page) not in allowed}
    )
    if invalid:
        return "belgede olmayan sayfalara atıf var: " + ", ".join(invalid)
    grounded = sum(bool(refs) for refs in items)
    if items and grounded / len(items) < MIN_GROUNDED:
        return (
            f"öğelerin yalnızca {grounded}/{len(items)} tanesi belgeye dayanıyor; en az %60'ı "
            "belgeden olmalı ve kaynak (source) göstermeli"
        )
    return None
