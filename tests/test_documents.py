"""Dosya okuma ve parçalama testleri."""

import pytest

from studypulse.rag import DocumentError, Page, chunk_pages, load_document


def test_pdf_pages_keep_numbers_and_turkish_text(sample_pdf_bytes):
    pages = load_document(sample_pdf_bytes, "ornek_ders.pdf")
    assert [p.number for p in pages] == [1, 2]
    assert "Sanallaştırma" in pages[1].text


def test_unsupported_extension_is_rejected():
    with pytest.raises(DocumentError, match="yalnızca PDF"):
        load_document(b"abc", "notlar.docx")


def test_broken_pdf_gives_friendly_error():
    with pytest.raises(DocumentError):
        load_document(b"%PDF-1.4 bozuk", "bozuk.pdf")


def test_empty_text_file_is_rejected():
    with pytest.raises(DocumentError, match="boş"):
        load_document(b"", "bos.txt")


def test_long_page_is_split_without_losing_page_number():
    page = Page(file="uzun.txt", number=3, text="Bu bir cümle. " * 300)
    chunks = chunk_pages([page], max_chars=500, overlap=50)
    assert len(chunks) > 1
    assert all(c.page == 3 and len(c.text) <= 500 for c in chunks)
    assert len({c.chunk_id for c in chunks}) == len(chunks)
