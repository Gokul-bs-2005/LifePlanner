import os
import re
import uuid
from typing import Dict, Any, List
from werkzeug.utils import secure_filename


ALLOWED_EXTENSIONS = {"pdf", "txt", "docx", "png", "jpg", "jpeg"}


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def extract_text_from_file(filepath: str, ext: str) -> str:
    """Safely extract text from PDF, DOCX, TXT, or basic image metadata."""
    ext = ext.lower()
    if ext == "txt":
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()[:15000]

    if ext == "pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(filepath)
            pages = [p.extract_text() or "" for p in reader.pages[:15]]
            return "\n".join(pages).strip()[:15000]
        except Exception as exc:
            return f"[Could not extract PDF text: {exc}]"

    if ext == "docx":
        try:
            from docx import Document

            doc = Document(filepath)
            return "\n".join(p.text for p in doc.paragraphs if p.text.strip())[:15000]
        except Exception as exc:
            return f"[Could not extract DOCX text: {exc}]"

    if ext in ("png", "jpg", "jpeg"):
        try:
            from PIL import Image

            with Image.open(filepath) as img:
                w, h = img.size
                fmt = img.format
            return f"Uploaded image ({fmt}, {w}x{h}px). Describe any dates or tasks in chat to add them."
        except Exception as exc:
            return f"[Uploaded image: {exc}]"

    return ""


def analyze_document_text(text: str, filename: str) -> Dict[str, Any]:
    """Extract summary, dates, deadlines, and proposed tasks from document text."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    summary = " ".join(lines[:4])[:500] if lines else f"Uploaded file '{filename}'."

    # Extract dates like YYYY-MM-DD, DD/MM/YYYY, Month DD
    date_patterns = re.findall(
        r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2}(?:,\s*\d{4})?)\b",
        text or "",
        flags=re.IGNORECASE,
    )
    extracted_dates = list(dict.fromkeys(date_patterns))[:10]

    # Extract actionable lines (tasks, deadlines, assignments, exams, meetings)
    action_keywords = ("submit", "deadline", "exam", "assignment", "complete", "review", "meeting", "prepare", "due", "project")
    proposed_tasks: List[Dict[str, Any]] = []
    for ln in lines:
        low = ln.lower()
        if any(k in low for k in action_keywords) and 6 <= len(ln) <= 180:
            priority = "High" if any(k in low for k in ("exam", "deadline", "urgent", "due")) else "Medium"
            proposed_tasks.append({
                "title": ln[:140],
                "priority": priority,
                "estimated_minutes": 60 if "exam" in low or "project" in low else 45,
            })
        if len(proposed_tasks) >= 8:
            break

    return {
        "summary": summary,
        "extracted_dates": extracted_dates,
        "proposed_tasks": proposed_tasks,
    }


def save_uploaded_file(file_storage, upload_folder: str) -> Dict[str, Any]:
    os.makedirs(upload_folder, exist_ok=True)
    orig = secure_filename(file_storage.filename or "upload.txt")
    ext = orig.rsplit(".", 1)[1].lower() if "." in orig else "txt"
    stored = f"{uuid.uuid4().hex}_{orig}"
    path = os.path.join(upload_folder, stored)
    file_storage.save(path)
    size = os.path.getsize(path)
    raw_text = extract_text_from_file(path, ext)
    analysis = analyze_document_text(raw_text, orig)
    return {
        "original_filename": orig,
        "stored_filename": stored,
        "file_type": ext,
        "file_size_bytes": size,
        "raw_text": raw_text,
        **analysis,
    }
