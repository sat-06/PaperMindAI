"""Input, file upload, and language validation helpers."""

from __future__ import annotations

import os
import re
from pathlib import Path

from fastapi import HTTPException, status

SUPPORTED_TRANSLATION_LANGUAGES: dict[str, str] = {
    "en-IN": "English (India)",
    "hi-IN": "Hindi",
    "bn-IN": "Bengali",
    "gu-IN": "Gujarati",
    "kn-IN": "Kannada",
    "ml-IN": "Malayalam",
    "mr-IN": "Marathi",
    "od-IN": "Odia",
    "pa-IN": "Punjabi",
    "ta-IN": "Tamil",
    "te-IN": "Telugu",
    "as-IN": "Assamese",
    "brx-IN": "Bodo",
    "doi-IN": "Dogri",
    "kok-IN": "Konkani",
    "ks-IN": "Kashmiri",
    "mai-IN": "Maithili",
    "mni-IN": "Manipuri",
    "ne-IN": "Nepali",
    "sa-IN": "Sanskrit",
    "sat-IN": "Santali",
    "sd-IN": "Sindhi",
    "ur-IN": "Urdu",
}

SUPPORTED_TTS_LANGUAGES: dict[str, dict[str, object]] = {
    "en-IN": {"name": "English (India)", "default_speaker": "shubh_en_narration"},
    "hi-IN": {"name": "Hindi", "default_speaker": "simran_hi_narration"},
    "bn-IN": {"name": "Bengali", "default_speaker": "roopa_bn_conversational"},
    "gu-IN": {"name": "Gujarati", "default_speaker": "pooja_gu_conversational"},
    "kn-IN": {"name": "Kannada", "default_speaker": "chaitra_kn_narration"},
    "ml-IN": {"name": "Malayalam", "default_speaker": "shubh"},
    "mr-IN": {"name": "Marathi", "default_speaker": "mrunal_mr_narration"},
    "od-IN": {"name": "Odia", "default_speaker": "shubh"},
    "pa-IN": {"name": "Punjabi", "default_speaker": "harpreet_pa_narration"},
    "ta-IN": {"name": "Tamil", "default_speaker": "gokul_ta_narration"},
    "te-IN": {"name": "Telugu", "default_speaker": "kavitha_te_narration"},
}

SUPPORTED_DOC_AI_LANGUAGES: dict[str, str] = {
    **SUPPORTED_TRANSLATION_LANGUAGES,
}

_FILENAME_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")


_ALLOWED_PDF_CONTENT_TYPES = {
    "application/pdf",
    "application/x-pdf",
    "application/octet-stream",
    "",
}


def validate_pdf_upload(filename: str | None, content_type: str | None = None) -> str:
    """Validate that the uploaded file is a PDF by extension and MIME type."""
    if not filename or not filename.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A PDF filename is required.",
        )
    if not Path(filename.strip()).name.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF (.pdf) files are allowed.",
        )
    normalized_ct = (content_type or "").split(";")[0].strip().lower()
    if normalized_ct not in _ALLOWED_PDF_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid content type '{normalized_ct}'. Only PDF files are allowed.",
        )
    return sanitize_filename(filename)


def sanitize_filename(filename: str) -> str:
    """Sanitize uploaded filename while preserving its .pdf extension."""
    base = Path(filename or "paper.pdf").name
    cleaned = _FILENAME_SAFE_RE.sub("_", base).strip("._")
    if not cleaned or cleaned.lower() == ".pdf":
        cleaned = "paper.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned[:160]


def validate_pdf_header(file_path: str | os.PathLike[str]) -> None:
    """Verify the uploaded file begins with a valid PDF magic header."""
    with open(file_path, "rb") as f:
        header = f.read(1024)
    if b"%PDF-" not in header:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is not a valid PDF document.",
        )
