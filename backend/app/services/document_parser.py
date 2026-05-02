from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from pypdf import PdfReader
from pptx import Presentation


class DocumentParseError(Exception):
    pass


SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx", ".pptx"}


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_into_chunks(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    chunks: list[str] = []
    current = []
    current_len = 0

    for paragraph in text.split("\n\n"):
        block = paragraph.strip()
        if not block:
            continue
        block_len = len(block) + 2
        if current and current_len + block_len > max_chars:
            chunks.append("\n\n".join(current).strip())
            current = [block]
            current_len = len(block)
        elif block_len > max_chars:
            for i in range(0, len(block), max_chars):
                chunks.append(block[i : i + max_chars].strip())
            current = []
            current_len = 0
        else:
            current.append(block)
            current_len += block_len

    if current:
        chunks.append("\n\n".join(current).strip())
    return [c for c in chunks if c]


def _parse_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(pages)


def _parse_docx(path: Path) -> str:
    doc = Document(str(path))
    return "\n".join(p.text for p in doc.paragraphs)


def _parse_pptx(path: Path) -> str:
    prs = Presentation(str(path))
    slides_text: list[str] = []
    for idx, slide in enumerate(prs.slides, start=1):
        parts: list[str] = [f"Слайд {idx}:"]
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text:
                parts.append(shape.text)
        slides_text.append("\n".join(parts))
    return "\n\n".join(slides_text)


def parse_document(path: Path, max_chars_per_chunk: int) -> tuple[str, list[str]]:
    extension = path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise DocumentParseError(
            f"Неподдерживаемый формат '{extension}'. Поддерживаются: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    if extension in {".txt", ".md"}:
        raw_text = path.read_text(encoding="utf-8", errors="ignore")
    elif extension == ".pdf":
        raw_text = _parse_pdf(path)
    elif extension == ".docx":
        raw_text = _parse_docx(path)
    else:
        raw_text = _parse_pptx(path)

    normalized = normalize_text(raw_text)
    if not normalized:
        raise DocumentParseError("Не удалось извлечь текст: файл пустой или содержит только служебные данные.")

    chunks = split_into_chunks(normalized, max_chars=max_chars_per_chunk)
    return normalized, chunks
