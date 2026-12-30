# AI-Based Job Placement Prediction System (PlaceAI)

A complete, functional, candidate-only full-stack web application built with **Python 3, Flask, SQLAlchemy, MySQL, PyMuPDF, Scikit-learn (Logistic Regression), Bootstrap 5, JavaScript, and Chart.js**.

Candidates can register, upload a PDF resume, review and confirm extracted skills, dynamically add additional skills, take skill-wise technical assessments, complete aptitude and written communication assessments, maintain self-reported academic/experience details, view charts on a modern dashboard, generate an estimated placement probability using Supervised Machine Learning (Logistic Regression), and receive a personalized improvement plan.

> **Important Note on Design Scope**
> - **Candidate-only application:** No admin login, admin panel, admin dashboard, admin roles, or attendance tracking exist.
> - **Question bank & ML training:** Seeded and trained via Python developer scripts (`seed_db.py`, `sql/init.sql`, `ml/train_model.py`).
> - **Honest ML disclaimer:** Predictions are probabilistic estimates, **not** guarantees of employment. The included CSV (`ml/placement_dataset.csv`) is a **synthetic demonstration dataset** and is clearly flagged as such throughout the UI.

---

## Folder Structure

```
Job placement prediction/
├── app.py                        # Flask app factory & local entrypoint (python app.py)
├── config.py                     # Environment-based configuration (MySQL primary + optional SQLite fallback)
├── database.py                   # SQLAlchemy, Flask-Login, and CSRFProtect instances
├── requirements.txt              # Python dependencies
├── .env.example                  # Sample environment configuration
├── seed_data_skills_tech.py      # Skills dictionary + 80 technical MCQs (10/skill for 8 skills)
├── seed_data_aptitude_comm.py    # 40 aptitude MCQs + 40 communication MCQs (10/category)
├── seed_db.py                    # Idempotent database seeding script
├── sql/
│   └── init.sql                  # Full MySQL schema (all 15 InnoDB tables, keys & indexes)
├── models/                       # SQLAlchemy ORM models (exact 15 tables)
├── routes/                       # Flask blueprints (main, auth, resume, skills, assessment)
├── services/                     # Resume parsing, skill matching, LLM generator, scoring, profile & recommendations
├── ml/
│   ├── generate_demo_dataset.py  # Generates clearly labelled synthetic demo CSV
│   ├── placement_dataset.csv     # Synthetic demonstration dataset (replace with real data for production)
│   ├── preprocessing.py          # Validation, leakage prevention, median imputation & StandardScaler
│   ├── train_model.py            # Stratified train/test split, Logistic Regression training & Joblib saving
│   ├── evaluate_model.py         # Accuracy, Precision, Recall, F1, Confusion Matrix, ROC-AUC & plots
│   ├── prediction.py             # Shared-pipeline inference (never treats missing scores as zero)
│   └── artifacts/                # Saved placement_model.joblib artifact
├── templates/                    # 15+ responsive Bootstrap 5 Jinja2 templates
├── static/
│   ├── css/style.css             # Custom responsive UI theme
│   ├── js/app.js                 # CSRF helper, sidebar drawer, dropzone, counter
│   └── images/ml/                # Generated confusion_matrix.png & roc_curve.png
├── uploads/                      # Private UUID-renamed PDF uploads (owner-only access)
└── tests/
    └── test_app.py               # Comprehensive Pytest suite
```

---

## Database Schema (15 MySQL Tables)

1. `users`
2. `candidate_profiles`
3. `resumes`
4. `skills`
5. `candidate_skills`
6. `questions`
7. `assessments`
8. `assessment_questions`
9. `candidate_answers`
10. `assessment_scores`
11. `aptitude_questions`
12. `communication_questions`
13. `placement_records`
14. `model_training_history`
15. `recommendations`

---

## Setup Instructions

### 1. Python Installation & Virtual Environment

Install **Python 3.10+** (tested on Python 3.11.9), then create and activate a virtual environment:

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Packages

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Update `SECRET_KEY` to a strong random string and set your database credentials.

### 4. MySQL Setup (Recommended / Production)

1. Install and start **MySQL 8.0+**.
2. Initialize the database and all 15 tables:
   ```bash
   mysql -u root -p < sql/init.sql
   ```
3. In `.env`, configure:
   ```env
   USE_SQLITE_FALLBACK=false
   DB_HOST=127.0.0.1
   DB_PORT=3306
   DB_NAME=job_placement_db
   DB_USER=root
   DB_PASSWORD=your_mysql_password
   ```
   *(Or set `DATABASE_URL=mysql+pymysql://user:pass@127.0.0.1:3306/job_placement_db?charset=utf8mb4` directly.)*

> **Development Convenience:** If MySQL is not yet installed locally, set `USE_SQLITE_FALLBACK=true` in `.env`. Tests always run cleanly in isolated in-memory SQLite.

### 5. Seed the Question Bank

```bash
python seed_db.py
```

This idempotently seeds:
- **36 technical skills** across Programming, Frontend, Backend, Database, Tools, and Data & ML (with aliases).
- **80 beginner/fresher technical MCQs** (10 each for Java, Python, JavaScript, HTML, CSS, React, SQL, and Node.js).
- **40 aptitude MCQs** (10 each for Logical Reasoning, Numerical Ability, Verbal Reasoning, Problem Solving).
- **40 communication MCQs** (10 each for Grammar, Vocabulary, Sentence Correction, Reading Comprehension).

### 6. Train the Logistic Regression Model

```bash
python -m ml.train_model
```

This validates `ml/placement_dataset.csv`, runs a stratified 80/20 train/test split, fits `SimpleImputer(median) + StandardScaler + LogisticRegression`, saves `ml/artifacts/placement_model.joblib`, writes evaluation charts to `static/images/ml/`, and logs the run in `model_training_history`.

To use **real historical placement records**:
1. Replace `ml/placement_dataset.csv` with anonymized genuine records containing columns:
   `technical_score,aptitude_score,communication_score,academic_percentage,experience_score,placement_status`
   (where `placement_status` is `1` = Placed, `0` = Not Placed; omit `data_source=synthetic_demo` or set `data_source=historical_real`).
2. Re-run `python -m ml.train_model`.

### 7. Run the Application

```bash
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

---

## Optional LLM API for Unknown Skills

When a candidate enters a skill without seeded questions (e.g., `AWS`, `Kubernetes`, `Rust`), the app **never** displays unrelated questions.

If you configure an OpenAI-compatible API endpoint in `.env`:
```env
LLM_API_KEY=your_api_key_here
LLM_API_URL=https://api.openai.com/v1/chat/completions
LLM_MODEL=gpt-4o-mini
```
Candidates can generate beginner MCQs for that skill. Generated questions are strictly validated (4 distinct options, valid `A/B/C/D` answer key, explanation) before saving. If `LLM_API_KEY` is blank or the API is unavailable, the UI clearly states that questions are not yet available for that skill.

---

## Running Automated Tests

```bash
pytest -v
```

The test suite verifies:
- Seeded question bank counts (10+ per initial skill & category)
- Registration, duplicate email prevention, weak password rejection, login/logout
- PDF resume upload, valid extraction, non-PDF/fake-PDF rejection, empty PDF, scanned-image PDF (`needs_ocr`), and corrupted PDF handling
- Accurate skill matching (`Java` vs `JavaScript`, `Git` vs `GitHub`, `C++`, `Node.js`, aliases)
- Manual skill addition, normalization, duplicate prevention, and unknown-skill handling
- Backend MCQ evaluation, hidden answers before submission, aptitude & communication scoring, and non-penalizing optional voice feedback
- CGPA-to-percentage conversion and experience score calculation
- Strict candidate-specific access control (403 on another candidate's resume, file download, assessment, and results)
- ML dataset validation, leakage prevention, model training, evaluation metrics, and prediction refusal when scores are missing

---

## Security Features

- Password hashing via Werkzeug (`scrypt`/`pbkdf2:sha256`)
- CSRF protection across all forms and AJAX/JSON endpoints (`Flask-WTF`)
- Strict session cookie flags (`HttpOnly`, `SameSite=Lax`, configurable `SESSION_COOKIE_SECURE`)
- Parameterized SQLAlchemy ORM queries everywhere (SQL injection protection)
- PDF-only uploads with extension, size (≤ 5 MB), and `%PDF-` magic-header checks + UUID filenames
- Strict per-candidate ownership verification on private routes and file downloads
- Environment-based secrets (`.env` excluded from Git)

---

## Deployment Checklist

1. Set `FLASK_ENV=production` and `SESSION_COOKIE_SECURE=true` (behind HTTPS).
2. Generate a strong random `SECRET_KEY`.
3. Connect to a managed MySQL instance (`USE_SQLITE_FALLBACK=false`) and run `sql/init.sql` + `python seed_db.py`.
4. Replace synthetic demo data with genuine historical records and run `python -m ml.train_model`.
5. Serve via a production WSGI server such as **Gunicorn** (Linux: `gunicorn -w 4 app:app`) or **Waitress** (Windows: `waitress-serve --port=5000 app:app`).
