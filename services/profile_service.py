"""Candidate profile helper functions (CGPA conversion, experience scoring, completion)."""

import json
from typing import Dict, List, Tuple
from models import CandidateProfile, Resume, CandidateSkill, Assessment


def convert_academic_to_percentage(score_type: str, value: float) -> Tuple[float, str]:
    """Convert percentage or CGPA (10-point or 4-point) to a normalized 0-100 percentage."""
    st = (score_type or "percentage").strip().lower()
    if value is None:
        return None, ""
    if st == "percentage":
        if not (0 <= value <= 100):
            return None, "Percentage must be between 0 and 100."
        return round(float(value), 2), ""
    if st == "cgpa_10":
        if not (0 <= value <= 10):
            return None, "CGPA (10-point scale) must be between 0 and 10."
        # Standard Indian university conversion approximation: CGPA * 9.5 (capped at 100)
        return round(min(float(value) * 9.5, 100.0), 2), ""
    if st == "cgpa_4":
        if not (0 <= value <= 4):
            return None, "GPA (4-point scale) must be between 0 and 4."
        return round((float(value) / 4.0) * 100.0, 2), ""
    return None, "Unsupported academic score type."


def parse_json_list(raw_json: str) -> List[Dict]:
    try:
        data = json.loads(raw_json or "[]")
        return data if isinstance(data, list) else []
    except (TypeError, ValueError):
        return []


def compute_experience_score(internships: List[Dict], projects: List[Dict]) -> float:
    """Compute a transparent 0-100 experience indicator from self-reported internships & projects.

    Weights:
    - Each internship: up to 25 pts (max 50 pts for 2+ internships)
    - Each project: up to 15 pts (max 45 pts for 3+ projects)
    - Deployed/GitHub URL bonus: +5 pts max
    """
    intern_pts = min(len(internships) * 25.0, 50.0)
    proj_pts = min(len(projects) * 15.0, 45.0)
    has_url = any(bool((p.get("url") or "").strip()) for p in projects)
    url_bonus = 5.0 if has_url else 0.0
    return round(min(intern_pts + proj_pts + url_bonus, 100.0), 2)


def compute_profile_completion(user_id: int, profile: CandidateProfile) -> Dict:
    """Compute transparent profile & workflow completion checklist."""
    has_academics = bool(
        profile
        and (profile.degree or profile.qualification)
        and profile.department
        and profile.college
        and profile.academic_percentage is not None
    )
    has_exp = bool(
        profile
        and (
            len(parse_json_list(profile.internships_json)) > 0
            or len(parse_json_list(profile.projects_json)) > 0
        )
    )
    has_resume = Resume.query.filter_by(user_id=user_id).count() > 0
    has_skills = CandidateSkill.query.filter_by(user_id=user_id).count() > 0
    has_tech = (
        Assessment.query.filter_by(
            user_id=user_id, assessment_type="technical", status="completed"
        ).count()
        > 0
    )
    has_apt = (
        Assessment.query.filter_by(
            user_id=user_id, assessment_type="aptitude", status="completed"
        ).count()
        > 0
    )
    has_comm = (
        Assessment.query.filter_by(
            user_id=user_id, assessment_type="communication", status="completed"
        ).count()
        > 0
    )

    steps = [
        ("Academic Profile", has_academics),
        ("Projects / Internships", has_exp),
        ("Resume Uploaded", has_resume),
        ("Skills Selected", has_skills),
        ("Technical Assessment", has_tech),
        ("Aptitude Assessment", has_apt),
        ("Communication Assessment", has_comm),
    ]
    done = sum(1 for _, ok in steps if ok)
    pct = round((done / len(steps)) * 100)
    return {
        "percentage": pct,
        "completed_steps": done,
        "total_steps": len(steps),
        "steps": steps,
    }
