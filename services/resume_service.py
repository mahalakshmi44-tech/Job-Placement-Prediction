"""PDF resume upload validation, PyMuPDF extraction, and structured analysis."""

import json
import os
import re
import uuid
from typing import Dict, List, Tuple
from werkzeug.utils import secure_filename
import fitz  # PyMuPDF

from database import db
from models import Resume
from services.skill_service import extract_skills_from_text, add_skill_to_candidate

PDF_MAGIC_BYTES = b"%PDF-"
MIN_MEANINGFUL_CHARS = 40


def validate_pdf_upload(file_storage, max_bytes: int) -> Tuple[bool, str]:
    """Validate extension, size, non-empty payload, and PDF magic header."""
    if not file_storage or not file_storage.filename:
        return False, "Please select a PDF file to upload."

    filename = file_storage.filename.strip()
    if "." not in filename or filename.rsplit(".", 1)[1].lower() != "pdf":
        return False, "Only PDF (.pdf) resume files are allowed."

    stream = file_storage.stream
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)

    if size == 0:
        return False, "The uploaded PDF file is empty (0 bytes)."
    if size > max_bytes:
        max_mb = round(max_bytes / (1024 * 1024), 1)
        return False, f"File exceeds the maximum allowed size of {max_mb} MB."

    header = stream.read(5)
    stream.seek(0)
    if header != PDF_MAGIC_BYTES:
        return False, "Invalid file content. The file does not appear to be a valid PDF document."

    return True, ""


def extract_text_from_pdf(file_path: str) -> Dict:
    """Extract text from PDF using PyMuPDF, accurately flagging empty/corrupted/scanned PDFs."""
    try:
        doc = fitz.open(file_path)
    except Exception:
        return {
            "status": "error",
            "message": "The PDF file appears to be corrupted or unreadable. Please export a clean PDF and try again.",
            "page_count": 0,
            "text": "",
        }

    try:
        page_count = doc.page_count
        if page_count == 0:
            return {
                "status": "empty",
                "message": "The uploaded PDF contains zero pages.",
                "page_count": 0,
                "text": "",
            }

        if doc.is_encrypted:
            return {
                "status": "error",
                "message": "The uploaded PDF is password-protected. Please upload an unlocked PDF resume.",
                "page_count": page_count,
                "text": "",
            }

        pages_text: List[str] = []
        has_images = False
        for page in doc:
            pages_text.append(page.get_text("text") or "")
            if page.get_images(full=False):
                has_images = True

        full_text = "\n".join(pages_text).strip()
        compact_len = len(re.sub(r"\s+", "", full_text))

        if compact_len == 0:
            if has_images:
                return {
                    "status": "needs_ocr",
                    "message": (
                        "This PDF appears to be a scanned image with no selectable text. "
                        "OCR is required to read it automatically. Please upload a text-based PDF "
                        "or add your skills manually on the Skill Selection page."
                    ),
                    "page_count": page_count,
                    "text": "",
                }
            return {
                "status": "empty",
                "message": (
                    "No readable text was found in this PDF. Please upload a text-based resume "
                    "or add your skills manually."
                ),
                "page_count": page_count,
                "text": "",
            }

        if compact_len < MIN_MEANINGFUL_CHARS and has_images:
            return {
                "status": "needs_ocr",
                "message": (
                    "Very little selectable text was detected alongside embedded images. "
                    "This resume may be scanned and require OCR. Please verify your skills manually."
                ),
                "page_count": page_count,
                "text": full_text,
            }

        return {
            "status": "processed",
            "message": f"Successfully extracted text from {page_count} page(s).",
            "page_count": page_count,
            "text": full_text,
        }
    except Exception:
        return {
            "status": "error",
            "message": "Unable to parse the PDF contents. The file may be malformed or corrupted.",
            "page_count": 0,
            "text": "",
        }
    finally:
        doc.close()


def _extract_section_lines(text: str, headings: List[str], max_lines: int = 8) -> List[str]:
    """Extract non-empty lines following a matching resume section heading."""
    lines = [ln.strip() for ln in text.splitlines()]
    heading_pattern = re.compile(
        r"^(?:" + "|".join(re.escape(h) for h in headings) + r")\s*[:\-]?\s*$",
        re.IGNORECASE,
    )
    all_headings = re.compile(
        r"^(?:education|academic|skills|technical skills|projects|academic projects|"
        r"internship|internships|experience|work experience|certifications|"
        r"achievements|summary|objective|contact|languages|hobbies|references)\s*[:\-]?\s*$",
        re.IGNORECASE,
    )

    captured: List[str] = []
    in_section = False
    for line in lines:
        if not line:
            continue
        if heading_pattern.match(line):
            in_section = True
            continue
        if in_section:
            if all_headings.match(line):
                break
            captured.append(line[:200])
            if len(captured) >= max_lines:
                break
    return captured


def _extract_education_hints(text: str) -> List[str]:
    """Extract education lines or degree mentions from resume text."""
    hints = _extract_section_lines(text, ["education", "academic", "academic background"], max_lines=6)
    if hints:
        return hints
    degree_pattern = re.compile(
        r".*\b(?:B\.?\s?Tech|B\.?\s?E|M\.?\s?Tech|M\.?\s?E|BCA|MCA|B\.?\s?Sc|M\.?\s?Sc|"
        r"Bachelor|Master|Diploma|Computer Science|Information Technology)\b.*",
        re.IGNORECASE,
    )
    matches = []
    for line in text.splitlines():
        clean = line.strip()
        if clean and degree_pattern.match(clean):
            matches.append(clean[:180])
            if len(matches) >= 5:
                break
    return matches


def analyze_resume_text(text: str) -> Dict:
    """Categorize extracted skills, projects, internships, and education details."""
    skills = extract_skills_from_text(text)

    categorized = {
        "Programming": [],
        "Frontend": [],
        "Backend": [],
        "Database": [],
        "Tools": [],
        "Data and ML": [],
        "Other": [],
    }
    for s in skills:
        cat = s["category"] if s["category"] in categorized else "Other"
        categorized[cat].append(s)

    projects = _extract_section_lines(
        text, ["projects", "academic projects", "personal projects", "key projects"], max_lines=10
    )
    internships = _extract_section_lines(
        text,
        ["internship", "internships", "experience", "work experience", "industrial training"],
        max_lines=10,
    )
    education = _extract_education_hints(text)

    # Extract email / graduation year / CGPA hints
    email_match = re.search(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", text)
    cgpa_match = re.search(r"(?:cgpa|gpa)\s*[:\-]?\s*(\d(?:\.\d{1,2})?)", text, re.IGNORECASE)
    pct_match = re.search(r"(\d{2}(?:\.\d{1,2})?)\s*%", text)

    return {
        "skills": skills,
        "categorized_skills": categorized,
        "projects": projects,
        "internships": internships,
        "education": education,
        "detected_email": email_match.group(0) if email_match else None,
        "detected_cgpa": float(cgpa_match.group(1)) if cgpa_match else None,
        "detected_percentage": float(pct_match.group(1)) if pct_match else None,
    }


def save_and_process_resume(user_id: int, file_storage, upload_folder: str, max_bytes: int) -> Tuple[Resume, bool, str]:
    """Validate, securely store, extract, and analyze a candidate's PDF resume."""
    ok, err = validate_pdf_upload(file_storage, max_bytes)
    if not ok:
        return None, False, err

    os.makedirs(upload_folder, exist_ok=True)
    orig_name = secure_filename(file_storage.filename) or "resume.pdf"
    stored_name = f"u{user_id}_{uuid.uuid4().hex}.pdf"
    file_path = os.path.join(upload_folder, stored_name)

    file_storage.stream.seek(0, os.SEEK_END)
    file_size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    file_storage.save(file_path)

    extraction = extract_text_from_pdf(file_path)
    analysis = analyze_resume_text(extraction["text"]) if extraction["status"] == "processed" else {}

    # Mark previous resumes inactive so latest is active
    Resume.query.filter_by(user_id=user_id, is_active=True).update({"is_active": False})

    resume = Resume(
        user_id=user_id,
        original_filename=orig_name,
        stored_filename=stored_name,
        file_path=file_path,
        file_size_bytes=file_size,
        mime_type="application/pdf",
        extraction_status=extraction["status"],
        extraction_message=extraction["message"],
        page_count=extraction["page_count"],
        extracted_text=extraction["text"],
        analysis_json=json.dumps(analysis),
        is_active=True,
    )
    db.session.add(resume)
    db.session.commit()

    # Add extracted skills as unconfirmed candidates for review (do NOT assume accuracy!)
    if extraction["status"] == "processed" and analysis.get("skills"):
        for s in analysis["skills"]:
            add_skill_to_candidate(
                user_id=user_id,
                raw_name=s["name"],
                source="resume",
                is_confirmed=False,
            )

    return resume, extraction["status"] == "processed", extraction["message"]
