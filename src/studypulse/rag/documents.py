"""Yüklenen dosyaları sayfa bilgisini koruyarak metin parçalarına böler.

Sayfa numarası her parçada saklanır; özetteki "dosya, sayfa" atfı buradan gelir.
Dosya boyutu ve sayfa sayısı sınırlıdır: hem maliyeti hem kötüye kullanımı sınırlar.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_PAGES = 120
MAX_CHUNKS = 600


class DocumentError(ValueError):
    """Dosya okunamadığında veya sınırları aştığında kullanıcıya gösterilecek hata."""


@dataclass(frozen=True)
class Page:
    """Bir dosyanın tek sayfasının düz metni."""

    file: str
    number: int
    text: str


@dataclass(frozen=True)
class Chunk:
    """Aranabilir en küçük metin birimi."""

    chunk_id: str
    file: str
    page: int
    text: str


def _clean(text: str) -> str:
    """PDF'ten gelen fazla boşlukları ve satır sonu tirelerini temizler."""
    text = re.sub(r"-\n(\w)", r"\1", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _check_size(data: bytes, filename: str) -> None:
    if not data:
        raise DocumentError(f"{filename} boş.")
    if len(data) > MAX_FILE_BYTES:
        raise DocumentError(f"{filename} 10 MB sınırını aşıyor.")


def load_pdf(data: bytes, filename: str) -> list[Page]:
    """PDF dosyasını sayfalara ayırır.

    Raises:
        DocumentError: Dosya bozuk, şifreli, metinsiz ya da çok büyükse.
    """
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    _check_size(data, filename)
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise DocumentError(f"{filename} şifreli; şifresiz bir kopya yükleyin.")
        if len(reader.pages) > MAX_PAGES:
            raise DocumentError(f"{filename} {MAX_PAGES} sayfa sınırını aşıyor.")
        pages = [
            Page(file=filename, number=i, text=_clean(p.extract_text() or ""))
            for i, p in enumerate(reader.pages, start=1)
        ]
    except PdfReadError as exc:
        raise DocumentError(f"{filename} okunamadı: PDF bozuk olabilir.") from exc

    pages = [p for p in pages if p.text]
    if not pages:
        raise DocumentError(
            f"{filename} içinde seçilebilir metin yok (taranmış görüntü olabilir)."
        )
    return pages


def load_text(data: bytes, filename: str) -> list[Page]:
    """Düz metin veya Markdown dosyasını tek sayfa olarak okur."""
    _check_size(data, filename)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DocumentError(f"{filename} UTF-8 metin değil.") from exc
    text = _clean(text)
    if not text:
        raise DocumentError(f"{filename} boş.")
    return [Page(file=filename, number=1, text=text)]


def load_document(data: bytes, filename: str) -> list[Page]:
    """Dosya uzantısına göre doğru okuyucuyu seçer."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        return load_pdf(data, filename)
    if lower.endswith((".txt", ".md")):
        return load_text(data, filename)
    raise DocumentError(f"{filename}: yalnızca PDF, TXT ve MD desteklenir.")


def chunk_pages(pages: list[Page], max_chars: int = 1200, overlap: int = 150) -> list[Chunk]:
    """Sayfaları, sayfa sınırını aşmadan ``max_chars`` uzunluğunda parçalara böler.

    Parçalar arasında ``overlap`` karakterlik örtüşme bırakılır; böylece iki parçanın
    sınırına denk gelen bir cümle aramada kaybolmaz.
    """
    if not 200 <= max_chars <= 4000 or not 0 <= overlap < max_chars // 2:
        raise ValueError("geçersiz parçalama ayarı")

    chunks: list[Chunk] = []
    for page in pages:
        text = page.text
        start, part = 0, 1
        while start < len(text):
            end = min(start + max_chars, len(text))
            if end < len(text):
                cut = max(text.rfind(". ", start, end), text.rfind("\n", start, end))
                if cut > start + max_chars // 2:
                    end = cut + 1
            piece = text[start:end].strip()
            if piece:
                chunks.append(
                    Chunk(f"{page.file}#s{page.number}-{part}", page.file, page.number, piece)
                )
                part += 1
            if end >= len(text):
                break
            start = end - overlap
        if len(chunks) > MAX_CHUNKS:
            raise DocumentError("Yüklenen notlar çok uzun; daha az dosya seçin.")
    return chunks
