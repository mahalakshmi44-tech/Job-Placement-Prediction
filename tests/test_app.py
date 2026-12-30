"""Comprehensive Pytest test suite for AI-Based Job Placement Prediction System."""

import io
import os
import shutil
import fitz  # PyMuPDF
import pandas as pd
import pytest

from app import create_app
from config import TestingConfig
from database import db
from models import (
    AptitudeQuestion,
    Assessment,
    CandidateSkill,
    CommunicationQuestion,
    Question,
    Resume,
    Skill,
    User,
)
from ml.generate_demo_dataset import generate_synthetic_dataset
from ml.preprocessing import validate_and_clean_dataset, FEATURE_COLUMNS, TARGET_COLUMN
from ml.train_model import train_and_save_model
from ml.prediction import predict_placement
from seed_db import seed_all
from services.assessment_service import analyze_spoken_transcript
from services.profile_service import convert_academic_to_percentage, compute_experience_score
from services.skill_service import extract_skills_from_text


def _make_text_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _make_blank_pdf_bytes() -> bytes:
    doc = fitz.open()
    doc.new_page()
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _make_scanned_image_pdf_bytes() -> bytes:
    """Create a PDF containing only a raster image and zero selectable text."""
    doc = fitz.open()
    page = doc.new_page()
    # Create a tiny valid 2x2 RGB pixmap (no text layer!)
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 20, 20), 0)
    pix.clear_with(200)
    page.insert_image(fitz.Rect(50, 50, 300, 300), pixmap=pix)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.fixture()
def app():
    app = create_app(TestingConfig)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    with app.app_context():
        db.create_all()
        seed_all()
        yield app
        db.session.remove()
        db.drop_all()
    if os.path.exists(TestingConfig.UPLOAD_FOLDER):
        shutil.rmtree(TestingConfig.UPLOAD_FOLDER, ignore_errors=True)


@pytest.fixture()
def client(app):
    return app.test_client()


def _register_user(client, email="alice@example.com", password="Password123", name="Alice Dev"):
    return client.post(
        "/register",
        data={
            "full_name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
            "qualification": "B.Tech",
            "department": "Computer Science",
            "graduation_year": "2026",
        },
        follow_redirects=True,
    )


def _login_user(client, email="alice@example.com", password="Password123"):
    return client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=True,
    )


def test_seed_counts_meet_requirements(app):
    with app.app_context():
        # Original 8 core skills have >= 10 MCQs
        for skill_name in ["Java", "Python", "JavaScript", "HTML", "CSS", "React", "SQL", "Node.js"]:
            skill = Skill.query.filter_by(name=skill_name).first()
            assert skill is not None, f"Missing seeded skill: {skill_name}"
            q_count = Question.query.filter_by(skill_id=skill.id).count()
            assert q_count >= 10, f"Expected >=10 questions for {skill_name}, got {q_count}"

        # EVERY single one of the 36 dictionary skills has >= 5 MCQs ready
        all_skills = Skill.query.all()
        assert len(all_skills) >= 36
        for sk in all_skills:
            assert sk.has_question_bank is True, f"{sk.name} should have question bank"
            assert Question.query.filter_by(skill_id=sk.id).count() >= 5, f"{sk.name} needs >=5 MCQs"

        for cat in ["logical_reasoning", "numerical_ability", "verbal_reasoning", "problem_solving"]:
            assert AptitudeQuestion.query.filter_by(category=cat).count() >= 10

        for cat in ["grammar", "vocabulary", "sentence_correction", "reading_comprehension"]:
            assert CommunicationQuestion.query.filter_by(category=cat).count() >= 10


def test_combined_technical_assessment_5_per_skill(client, app):
    _register_user(client)
    # Add 4 skills including ones that previously had no questions (Spring Boot, MySQL, REST API, Bootstrap)
    for skill_name in ["Spring Boot", "MySQL", "REST API", "Bootstrap"]:
        r = client.post("/api/skills/add", json={"name": skill_name})
        assert r.status_code == 200 and r.get_json()["skill"]["has_question_bank"] is True

    # Start ONE combined assessment covering all 4 skills (5 MCQs each = 20 total)
    res_start = client.post("/assessment/technical/start-combined", follow_redirects=False)
    assert res_start.status_code == 302
    take_url = res_start.headers["Location"]
    aid = int(take_url.rstrip("/").split("/")[-1])

    take_page = client.get(take_url)
    assert take_page.status_code == 200
    assert b"Spring Boot Section" in take_page.data
    assert b"MySQL Section" in take_page.data
    assert b"REST API Section" in take_page.data
    assert b"Bootstrap Section" in take_page.data

    # Answer all 20 correctly
    with app.app_context():
        a = db.session.get(Assessment, aid)
        assert a.total_questions == 20
        form_data = {}
        for item in a.items:
            q = db.session.get(Question, item.question_ref_id)
            form_data[f"answer_{item.id}"] = q.correct_option

    res_sub = client.post(take_url, data=form_data, follow_redirects=True)
    assert res_sub.status_code == 200
    assert b"100.0%" in res_sub.data
    assert b"Spring Boot" in res_sub.data and b"MySQL" in res_sub.data
    # Verify per-skill scores appear in candidate summary / results list
    res_list = client.get("/results")
    assert res_list.status_code == 200
    assert b"Spring Boot" in res_list.data
    assert b"REST API" in res_list.data
    assert b"Bootstrap" in res_list.data
    assert b"4 skill(s) completed" in res_list.data


def test_registration_login_and_duplicate_prevention(client, app):
    # Weak password fails
    res = _register_user(client, email="weak@example.com", password="short")
    assert res.status_code == 400

    # Valid registration succeeds
    res = _register_user(client, email="alice@example.com", password="Password123")
    assert res.status_code == 200
    assert b"Welcome, Alice Dev" in res.data

    # Logout and prevent duplicate registration
    client.post("/logout", follow_redirects=True)
    res_dup = _register_user(client, email="alice@example.com", password="Password123")
    assert res_dup.status_code == 400
    assert b"already exists" in res_dup.data

    # Wrong password rejected
    res_bad = _login_user(client, email="alice@example.com", password="WrongPassword1")
    assert res_bad.status_code == 401

    # Valid login succeeds
    res_ok = _login_user(client, email="alice@example.com", password="Password123")
    assert res_ok.status_code == 200
    assert b"Candidate Dashboard" in res_ok.data


def test_resume_upload_extraction_and_edge_cases(client, app):
    _register_user(client)

    # 1. Valid text PDF with skills
    text = (
        "EDUCATION\nB.Tech Computer Science 2026\n"
        "TECHNICAL SKILLS\nPython, React, SQL, Node.js, C++, Git, Docker\n"
        "PROJECTS\nSmart Job Tracker built with Flask and React\n"
        "INTERNSHIPS\nSoftware Intern at TechCorp\n"
    )
    pdf_bytes = _make_text_pdf_bytes(text)
    res = client.post(
        "/resume/upload",
        data={"resume": (io.BytesIO(pdf_bytes), "alice_resume.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Successfully extracted text" in res.data
    assert b"Python" in res.data
    assert b"React" in res.data

    # 2. Non-PDF rejected
    res_txt = client.post(
        "/resume/upload",
        data={"resume": (io.BytesIO(b"hello world"), "notes.txt")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res_txt.status_code == 400
    assert b"Only PDF" in res_txt.data

    # 3. Fake PDF extension with bad magic bytes rejected
    res_fake = client.post(
        "/resume/upload",
        data={"resume": (io.BytesIO(b"not really a pdf"), "fake.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res_fake.status_code == 400
    assert b"Invalid file content" in res_fake.data

    # 4. Empty text PDF flagged as empty
    blank_bytes = _make_blank_pdf_bytes()
    res_blank = client.post(
        "/resume/upload",
        data={"resume": (io.BytesIO(blank_bytes), "blank.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res_blank.status_code == 200
    assert b"No readable text" in res_blank.data

    # 5. Scanned image PDF flagged as needs_ocr
    scan_bytes = _make_scanned_image_pdf_bytes()
    res_scan = client.post(
        "/resume/upload",
        data={"resume": (io.BytesIO(scan_bytes), "scanned.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res_scan.status_code == 200
    assert b"OCR" in res_scan.data

    # 6. Corrupted PDF bytes (starts with %PDF- but malformed)
    corrupt_bytes = b"%PDF-1.4\n%%%corrupted garbage bytes%%%"
    res_corrupt = client.post(
        "/resume/upload",
        data={"resume": (io.BytesIO(corrupt_bytes), "corrupt.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res_corrupt.status_code == 200
    assert b"corrupted" in res_corrupt.data.lower()


def test_skill_extraction_precision(app):
    with app.app_context():
        extracted = extract_skills_from_text("Experienced in JavaScript, ReactJS, C++, and Node.js with GitHub.")
        names = {e["name"] for e in extracted}
        assert "JavaScript" in names
        assert "React" in names
        assert "C++" in names
        assert "Node.js" in names
        assert "GitHub" in names
        # Must NOT falsely match 'Java' inside 'JavaScript' or 'Git' inside 'GitHub'
        assert "Java" not in names
        assert "Git" not in names


def test_manual_skill_addition_duplicate_prevention_and_unknown_skill(client, app):
    _register_user(client)

    # Add known skill via API
    r1 = client.post("/api/skills/add", json={"name": "reactjs"})
    assert r1.status_code == 200
    d1 = r1.get_json()
    assert d1["ok"] is True
    assert d1["created"] is True
    assert d1["skill"]["name"] == "React"

    # Duplicate prevented case-insensitively
    r2 = client.post("/api/skills/add", json={"name": "REACT"})
    assert r2.status_code == 200
    d2 = r2.get_json()
    assert d2["ok"] is True
    assert d2["created"] is False

    # Add unknown custom skill
    r3 = client.post("/api/skills/add", json={"name": "Kubernetes"})
    assert r3.status_code == 200
    d3 = r3.get_json()
    assert d3["ok"] is True
    assert d3["skill"]["has_question_bank"] is False

    # Starting assessment on unknown skill shows clear notice (no unrelated questions!)
    with app.app_context():
        k8s = Skill.query.filter_by(name="Kubernetes").first()
        k8s_id = k8s.id
    r_start = client.post(f"/assessment/technical/start/{k8s_id}", follow_redirects=True)
    assert r_start.status_code == 200
    assert b"not yet available" in r_start.data


def test_technical_aptitude_communication_assessments_and_scoring(client, app):
    _register_user(client)

    # 1. Technical assessment (Python)
    with app.app_context():
        py_skill = Skill.query.filter_by(name="Python").first()
        py_id = py_skill.id

    res_start = client.post(f"/assessment/technical/start/{py_id}", follow_redirects=False)
    assert res_start.status_code == 302
    take_url = res_start.headers["Location"]
    assessment_id = int(take_url.rstrip("/").split("/")[-1])

    # Answers must NOT be revealed before submission
    res_page = client.get(take_url)
    assert res_page.status_code == 200
    assert b"correct_option" not in res_page.data
    assert b"Explanation:" not in res_page.data

    # Build answers: get all 10 right
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        form_data = {}
        for item in assessment.items:
            q = db.session.get(Question, item.question_ref_id)
            form_data[f"answer_{item.id}"] = q.correct_option

    res_sub = client.post(take_url, data=form_data, follow_redirects=True)
    assert res_sub.status_code == 200
    assert b"100.0%" in res_sub.data
    assert b"Explanation:" in res_sub.data

    # 2. Aptitude assessment (all 4 categories)
    res_apt_start = client.post("/assessment/aptitude/start", follow_redirects=False)
    apt_url = res_apt_start.headers["Location"]
    apt_id = int(apt_url.rstrip("/").split("/")[-1])
    with app.app_context():
        apt_a = db.session.get(Assessment, apt_id)
        apt_data = {}
        for idx, item in enumerate(apt_a.items):
            q = db.session.get(AptitudeQuestion, item.question_ref_id)
            # Get half right deliberately (50%)
            apt_data[f"answer_{item.id}"] = q.correct_option if idx % 2 == 0 else ("A" if q.correct_option != "A" else "B")

    res_apt_sub = client.post(apt_url, data=apt_data, follow_redirects=True)
    assert res_apt_sub.status_code == 200
    assert b"50.0%" in res_apt_sub.data

    # 3. Communication assessment (with empty voice transcript -> NO penalty!)
    res_comm_start = client.post("/assessment/communication/start", follow_redirects=False)
    comm_url = res_comm_start.headers["Location"]
    comm_id = int(comm_url.rstrip("/").split("/")[-1])
    with app.app_context():
        comm_a = db.session.get(Assessment, comm_id)
        comm_data = {"voice_transcript": "", "voice_duration": "0"}
        for item in comm_a.items:
            q = db.session.get(CommunicationQuestion, item.question_ref_id)
            comm_data[f"answer_{item.id}"] = q.correct_option

    res_comm_sub = client.post(comm_url, data=comm_data, follow_redirects=True)
    assert res_comm_sub.status_code == 200
    assert b"100.0%" in res_comm_sub.data

    # Optional voice feedback helper
    vf = analyze_spoken_transcript("")
    assert vf["available"] is False
    vf2 = analyze_spoken_transcript("Hello I am a computer science graduate building Flask apps", 20)
    assert vf2["available"] is True
    assert vf2["word_count"] == 10


def test_profile_helpers_and_cgpa_conversion():
    pct, err = convert_academic_to_percentage("cgpa_10", 8.0)
    assert err == ""
    assert pct == 76.0

    pct_bad, err_bad = convert_academic_to_percentage("cgpa_10", 12.0)
    assert pct_bad is None
    assert "between 0 and 10" in err_bad

    exp = compute_experience_score([{"title": "Intern"}], [{"title": "App", "url": "https://example.com"}])
    assert exp == 45.0


def test_candidate_access_control_isolation(client, app):
    # User A registers, uploads resume, starts assessment
    _register_user(client, email="usera@example.com", name="User A")
    pdf_bytes = _make_text_pdf_bytes("Python SQL Flask Resume for User A")
    client.post(
        "/resume/upload",
        data={"resume": (io.BytesIO(pdf_bytes), "a.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    with app.app_context():
        py_id = Skill.query.filter_by(name="Python").first().id
        resume_a_id = Resume.query.first().id

    res_start = client.post(f"/assessment/technical/start/{py_id}", follow_redirects=False)
    assessment_a_id = int(res_start.headers["Location"].rstrip("/").split("/")[-1])
    client.post("/logout", follow_redirects=True)

    # User B registers and attempts to access User A's private resources
    _register_user(client, email="userb@example.com", name="User B")
    assert client.get(f"/resume/analysis/{resume_a_id}").status_code == 403
    assert client.get(f"/resume/file/{resume_a_id}").status_code == 403
    assert client.get(f"/assessment/technical/{assessment_a_id}").status_code == 403
    assert client.get(f"/results/{assessment_a_id}").status_code == 403


def test_ml_dataset_validation_training_and_prediction(tmp_path):
    # 1. Invalid dataset missing required columns raises ValueError
    bad_df = pd.DataFrame({"technical_score": [70, 80]})
    with pytest.raises(ValueError, match="missing required column"):
        validate_and_clean_dataset(bad_df)

    # 2. Target column is never in feature list (no leakage)
    assert TARGET_COLUMN not in FEATURE_COLUMNS

    # 3. Single-class target raises ValueError
    one_class = pd.DataFrame(
        {
            "technical_score": [70] * 25,
            "aptitude_score": [60] * 25,
            "communication_score": [65] * 25,
            "academic_percentage": [75] * 25,
            "experience_score": [50] * 25,
            "placement_status": [1] * 25,
        }
    )
    with pytest.raises(ValueError, match="both classes"):
        validate_and_clean_dataset(one_class)

    # 4. Generate demo dataset, train model, save artifact
    csv_path = str(tmp_path / "demo.csv")
    model_path = str(tmp_path / "model.joblib")
    plots_dir = str(tmp_path / "plots")
    generate_synthetic_dataset(n_samples=150, seed=7, output_path=csv_path)

    bundle = train_and_save_model(
        dataset_path=csv_path,
        model_path=model_path,
        plots_dir=plots_dir,
        save_to_db=False,
    )
    assert bundle["is_synthetic_demo"] is True
    assert os.path.exists(model_path)
    assert "accuracy" in bundle["metrics"]
    assert "precision" in bundle["metrics"]
    assert "recall" in bundle["metrics"]
    assert "f1_score" in bundle["metrics"]
    assert "confusion_matrix" in bundle["metrics"]
    assert "roc_auc" in bundle["metrics"]

    # 5. Prediction rejects missing scores (never treats them as 0!)
    res_missing = predict_placement(
        model_path,
        {
            "technical_score": 80,
            "aptitude_score": None,
            "communication_score": 70,
            "academic_percentage": 75,
            "experience_score": 50,
        },
    )
    assert res_missing["ok"] is False
    assert "Aptitude Assessment Score" in res_missing["missing_fields"]

    # 6. Complete candidate inputs produce valid probability & demo warning
    res_ok = predict_placement(
        model_path,
        {
            "technical_score": 85,
            "aptitude_score": 78,
            "communication_score": 80,
            "academic_percentage": 82,
            "experience_score": 65,
        },
    )
    assert res_ok["ok"] is True
    assert 0.0 <= res_ok["placement_probability"] <= 100.0
    assert res_ok["is_synthetic_demo"] is True
    assert "not a guarantee" in res_ok["disclaimer"].lower()
