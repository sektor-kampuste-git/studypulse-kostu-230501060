"""Kişisel veri kalıplarını maskeleme (KVKK: veri en aza indirme).

İki yerde kullanılır:
    * iz kayıtlarında kullanıcı girdisi (``tracing``),
    * asistan cevabında çıktı filtresi: yüklenen notta bir öğrencinin TCKN'si ya da telefonu
      geçse bile model bunu ekrana yazamaz (red team R10).
Kalıplar kabadır; amaç kazara sızıntıyı engellemektir, kişisel veri tespiti değildir.
"""

from __future__ import annotations

import re

PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "<e-posta>"),
    (re.compile(r"(\+90\s?|\b0)5\d{2}\s?\d{3}\s?\d{2}\s?\d{2}\b"), "<telefon>"),
    (re.compile(r"\b[1-9]\d{10}\b"), "<tckn>"),  # TCKN 0 ile başlamaz
    (re.compile(r"\bTR\d{2}[\d ]{20,30}\b", re.I), "<iban>"),
]


def redact(text: str) -> str:
    """E-posta, telefon, TCKN ve IBAN kalıplarını etiketle değiştirir."""
    for pattern, label in PATTERNS:
        text = pattern.sub(label, text)
    return text
