from pathlib import Path
from typing import Any


class ScannedPDFError(ValueError):
    pass


class InvalidPDFError(ValueError):
    pass


def extract_pages(pdf_path: Path, max_pages: int) -> list[dict[str, Any]]:
    import pymupdf

    try:
        with pymupdf.open(pdf_path) as document:
            if document.is_encrypted:
                raise InvalidPDFError("Password-protected PDFs are not supported")
            if document.page_count > max_pages:
                raise InvalidPDFError(f"PDF has {document.page_count} pages; the limit is {max_pages}")
            pages = [{"page": page.number + 1, "text": page.get_text("text", sort=True).strip()}
                     for page in document]
    except InvalidPDFError:
        raise
    except Exception as exc:
        raise InvalidPDFError("The uploaded file is not a readable PDF") from exc
    if not any(page["text"] for page in pages):
        raise ScannedPDFError("This PDF has no selectable text. Scanned PDFs are not supported yet.")
    return pages


def chunk_pages(pages: list[dict[str, Any]], tokenizer, chunk_tokens: int = 384,
                overlap_tokens: int = 60) -> list[dict[str, Any]]:
    step = chunk_tokens - overlap_tokens
    if chunk_tokens < 350 or chunk_tokens > 400 or overlap_tokens < 0 or step <= 0:
        raise ValueError("Chunk settings must be 350–400 tokens with a smaller nonnegative overlap")
    chunks = []
    for page in pages:
        text = page["text"].strip()
        if not text:
            continue
        token_ids = tokenizer.encode(text, add_special_tokens=False)
        for offset in range(0, len(token_ids), step):
            window = token_ids[offset:offset + chunk_tokens]
            if not window:
                continue
            chunks.append({
                "text": tokenizer.decode(window, skip_special_tokens=True, clean_up_tokenization_spaces=False).strip(),
                "page": page.get("page"),
                "source": page.get("source", "pdf"),
            })
            if offset + chunk_tokens >= len(token_ids):
                break
    return [chunk for chunk in chunks if chunk["text"]]
