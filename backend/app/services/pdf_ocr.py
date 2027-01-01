"""Real PDF text extraction with automatic Tesseract OCR fallback for scanned/image PDFs."""
import io
import re
import shutil
from pathlib import Path
from typing import Any

MIN_TEXT_LAYER_CHARS_PER_PAGE = 25
OCR_RENDER_DPI = 220
MAX_OCR_PAGES = 25


def is_tesseract_available() -> bool:
    return shutil.which("tesseract") is not None


def get_ocr_status() -> dict[str, Any]:
    binary = shutil.which("tesseract")
    version = None
    has_pytesseract = False
    has_pymupdf = False
    has_pypdf = False
    try:
        import pytesseract  # noqa: F401
        has_pytesseract = True
        if binary:
            version = str(pytesseract.get_tesseract_version())
    except Exception:
        pass
    try:
        import fitz  # noqa: F401
        has_pymupdf = True
    except Exception:
        pass
    try:
        import pypdf  # noqa: F401
        has_pypdf = True
    except Exception:
        pass
    return {
        "tesseract_installed": bool(binary),
        "tesseract_path": binary,
        "tesseract_version": version,
        "pytesseract_installed": has_pytesseract,
        "pymupdf_installed": has_pymupdf,
        "pypdf_installed": has_pypdf,
        "ocr_ready": bool(binary and has_pytesseract and has_pymupdf),
    }


def _clean_text(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _ocr_page_with_fitz(page) -> str:
    import pytesseract
    from PIL import Image

    pix = page.get_pixmap(dpi=OCR_RENDER_DPI, alpha=False)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    # Light grayscale conversion improves OCR accuracy on photographed/scanned sheets.
    gray = img.convert("L")
    return pytesseract.image_to_string(gray, lang="eng") or ""


def extract_text_from_pdf_path(pdf_path: Path) -> dict[str, Any]:
    """Extract text from a PDF file using text-layer first, falling back to Tesseract OCR per page."""
    warnings: list[str] = []
    ocr_available = is_tesseract_available()
    page_texts: list[str] = []
    text_layer_pages = 0
    ocr_pages = 0
    total_pages = 0

    try:
        import fitz  # PyMuPDF

        doc = fitz.open(str(pdf_path))
        total_pages = len(doc)
        try:
            for idx in range(total_pages):
                page = doc[idx]
                native = _clean_text(page.get_text("text") or "")
                if len(native) >= MIN_TEXT_LAYER_CHARS_PER_PAGE:
                    page_texts.append(native)
                    text_layer_pages += 1
                    continue

                # Sparse or image-only page: attempt Tesseract OCR fallback.
                if idx >= MAX_OCR_PAGES:
                    warnings.append(f"OCR skipped past page {MAX_OCR_PAGES} to bound processing time.")
                    if native:
                        page_texts.append(native)
                    continue

                if ocr_available:
                    try:
                        ocr_text = _clean_text(_ocr_page_with_fitz(page))
                        if ocr_text:
                            page_texts.append(ocr_text)
                            ocr_pages += 1
                        elif native:
                            page_texts.append(native)
                            text_layer_pages += 1
                    except Exception as exc:
                        warnings.append(f"OCR failed on page {idx + 1}: {exc}")
                        if native:
                            page_texts.append(native)
                else:
                    warnings.append("Scanned page detected but Tesseract OCR is not installed on the server.")
                    if native:
                        page_texts.append(native)
        finally:
            doc.close()
    except Exception as fitz_exc:
        # Secondary text-layer fallback via pypdf
        try:
            from pypdf import PdfReader

            reader = PdfReader(str(pdf_path))
            total_pages = len(reader.pages)
            for p in reader.pages:
                native = _clean_text(p.extract_text() or "")
                if native:
                    page_texts.append(native)
                    text_layer_pages += 1
            if total_pages > 0 and text_layer_pages == 0:
                warnings.append("No text layer found; install PyMuPDF + Tesseract OCR to scan image PDFs.")
        except Exception as pypdf_exc:
            return {
                "text": "",
                "method": "unavailable",
                "pages": 0,
                "text_layer_pages": 0,
                "ocr_pages": 0,
                "warning": f"PDF parsing failed ({fitz_exc}; {pypdf_exc}).",
            }

    combined = _clean_text("\n\n".join(t for t in page_texts if t))
    if text_layer_pages > 0 and ocr_pages > 0:
        method = "hybrid"
    elif ocr_pages > 0:
        method = "ocr"
    elif text_layer_pages > 0:
        method = "text-layer"
    elif not ocr_available:
        method = "unavailable"
    else:
        method = "empty"

    if not combined and not warnings:
        warnings.append("No readable text could be extracted from this PDF.")

    return {
        "text": combined,
        "method": method,
        "pages": total_pages,
        "text_layer_pages": text_layer_pages,
        "ocr_pages": ocr_pages,
        "warning": " ".join(dict.fromkeys(warnings)) if warnings else None,
    }
