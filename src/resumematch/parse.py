"""Read resume text from PDF, Word (.docx) or plain-text files."""

from __future__ import annotations

import io
import re
from pathlib import Path


class ResumeReadError(ValueError):
    pass


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as e:  # pypdf raises many different error types
        raise ResumeReadError(f"Could not read this PDF ({e.__class__.__name__}).") from e


def _docx(data: bytes) -> str:
    from docx import Document

    try:
        d = Document(io.BytesIO(data))
    except Exception as e:
        raise ResumeReadError("Could not read this Word file.") from e
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            parts.append(" | ".join(c.text for c in row.cells))
    return "\n".join(parts)


def clean(text: str) -> str:
    text = text.replace("\x00", " ").replace(" ", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def read_resume(name: str, data: bytes) -> str:
    """Text of an uploaded resume. Raises ResumeReadError with a user-friendly message."""
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        text = _pdf(data)
    elif ext == ".docx":
        text = _docx(data)
    elif ext in (".txt", ".md"):
        text = data.decode("utf-8", errors="replace")
    else:
        raise ResumeReadError("Please upload a PDF, Word (.docx) or .txt file.")
    text = clean(text)
    if len(text) < 50:
        raise ResumeReadError("Very little text was found. If this is a scanned PDF, "
                              "please upload a text-based PDF or Word file.")
    return text


_EXP_RE = re.compile(
    r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)\.?\s*(?:and\s+\d{1,2}\s*months?\s*)?"
    r"(?:of\s+)?(?:(?:total|overall|professional|work|industry|relevant|hands-on|it)\s+)*"
    r"(?:experience|exp\b)", re.I)


def guess_experience(text: str) -> float | None:
    """Years of experience the resume states, e.g. '3 years of experience' -> 3.0.

    Only explicit statements are used (dates are skipped: they mix study and work).
    Returns None when the resume does not say.
    """
    vals = [float(m.group(1)) for m in _EXP_RE.finditer(text or "")]
    vals = [v for v in vals if v <= 40]
    return max(vals) if vals else None
