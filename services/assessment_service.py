"""Dynamic assessment creation, backend scoring, and candidate score summarization."""

import json
import random
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from database import db
from models import (
    Assessment,
    AssessmentQuestion,
    AssessmentScore,
    AptitudeQuestion,
    CandidateAnswer,
    CommunicationQuestion,
    Question,
    Skill,
)

APTITUDE_CATEGORIES = [
    ("logical_reasoning", "Logical Reasoning"),
    ("numerical_ability", "Numerical Ability"),
    ("verbal_reasoning", "Verbal Reasoning"),
    ("problem_solving", "Problem Solving"),
]

COMMUNICATION_CATEGORIES = [
    ("grammar", "Grammar"),
    ("vocabulary", "Vocabulary"),
    ("sentence_correction", "Sentence Correction"),
    ("reading_comprehension", "Reading Comprehension"),
]


def _calculate_percentage(correct: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return round((correct / total) * 100.0, 2)


def create_technical_assessment(
    user_id: int, skill: Skill, num_questions: int = 5
) -> Tuple[Optional[Assessment], str]:
    """Create a skill-specific technical assessment (default 5 MCQs) from the question bank."""
    pool = Question.query.filter_by(skill_id=skill.id).all()
    if not pool:
        return (
            None,
            f"Questions are not yet available for '{skill.name}'. "
            "Please pick another skill or configure LLM_API_KEY to generate questions.",
        )

    selected = pool if len(pool) <= num_questions else random.sample(pool, num_questions)
    assessment = Assessment(
        user_id=user_id,
        assessment_type="technical",
        skill_id=skill.id,
        skill_name=skill.name,
        status="in_progress",
        total_questions=len(selected),
        correct_answers=0,
        score_percentage=None,
        metadata_json=json.dumps({"mode": "single", "skills": [skill.name]}),
    )
    db.session.add(assessment)
    db.session.flush()

    for idx, q in enumerate(selected, start=1):
        db.session.add(
            AssessmentQuestion(
                assessment_id=assessment.id,
                question_source="technical",
                question_ref_id=q.id,
                category_or_skill=skill.name,
                display_order=idx,
            )
        )

    db.session.commit()
    return assessment, ""


def create_combined_technical_assessment(
    user_id: int, skills: List[Skill], per_skill: int = 5
) -> Tuple[Optional[Assessment], str]:
    """Create ONE combined technical assessment containing `per_skill` MCQs for every selected skill."""
    selected_pairs: List[Tuple[str, Question]] = []
    included_skill_names: List[str] = []

    for skill in skills:
        pool = Question.query.filter_by(skill_id=skill.id).all()
        if not pool:
            continue
        take = pool if len(pool) <= per_skill else random.sample(pool, per_skill)
        included_skill_names.append(skill.name)
        for q in take:
            selected_pairs.append((skill.name, q))

    if not selected_pairs:
        return (
            None,
            "No questions are available yet for your selected skills. Please add skills from the catalog first.",
        )

    title = (
        f"Combined Technical Assessment ({len(included_skill_names)} Skills)"
        if len(included_skill_names) > 1
        else included_skill_names[0]
    )
    single_skill_id = skills[0].id if len(included_skill_names) == 1 and skills else None

    assessment = Assessment(
        user_id=user_id,
        assessment_type="technical",
        skill_id=single_skill_id if len(included_skill_names) == 1 else None,
        skill_name=title,
        status="in_progress",
        total_questions=len(selected_pairs),
        correct_answers=0,
        score_percentage=None,
        metadata_json=json.dumps(
            {
                "mode": "combined" if len(included_skill_names) > 1 else "single",
                "per_skill": per_skill,
                "skills": included_skill_names,
            }
        ),
    )
    db.session.add(assessment)
    db.session.flush()

    for idx, (s_name, q) in enumerate(selected_pairs, start=1):
        db.session.add(
            AssessmentQuestion(
                assessment_id=assessment.id,
                question_source="technical",
                question_ref_id=q.id,
                category_or_skill=s_name,
                display_order=idx,
            )
        )

    db.session.commit()
    return assessment, ""


def create_aptitude_assessment(
    user_id: int, per_category: int = 5, selected_category: Optional[str] = None
) -> Tuple[Optional[Assessment], str]:
    """Create an aptitude assessment across all 4 categories (or a specific category)."""
    valid_keys = {k for k, _ in APTITUDE_CATEGORIES}
    chosen: List[AptitudeQuestion] = []

    if selected_category and selected_category in valid_keys:
        pool = AptitudeQuestion.query.filter_by(category=selected_category).all()
        chosen = pool if len(pool) <= 10 else random.sample(pool, 10)
        label = dict(APTITUDE_CATEGORIES)[selected_category]
    else:
        for cat_key, _ in APTITUDE_CATEGORIES:
            pool = AptitudeQuestion.query.filter_by(category=cat_key).all()
            if pool:
                take = min(per_category, len(pool))
                chosen.extend(random.sample(pool, take))
        label = "Full Aptitude Assessment"

    if not chosen:
        return None, "Aptitude question bank is empty. Please run seed_db.py first."

    assessment = Assessment(
        user_id=user_id,
        assessment_type="aptitude",
        skill_name=label,
        status="in_progress",
        total_questions=len(chosen),
        correct_answers=0,
        score_percentage=None,
        metadata_json=json.dumps({"category_filter": selected_category or "all"}),
    )
    db.session.add(assessment)
    db.session.flush()

    for idx, q in enumerate(chosen, start=1):
        db.session.add(
            AssessmentQuestion(
                assessment_id=assessment.id,
                question_source="aptitude",
                question_ref_id=q.id,
                category_or_skill=q.category,
                display_order=idx,
            )
        )

    db.session.commit()
    return assessment, ""


def create_communication_assessment(
    user_id: int, per_category: int = 5, selected_category: Optional[str] = None
) -> Tuple[Optional[Assessment], str]:
    """Create a communication assessment covering grammar, vocabulary, sentence correction, and reading."""
    valid_keys = {k for k, _ in COMMUNICATION_CATEGORIES}
    chosen: List[CommunicationQuestion] = []

    if selected_category and selected_category in valid_keys:
        pool = CommunicationQuestion.query.filter_by(category=selected_category).all()
        chosen = pool if len(pool) <= 10 else random.sample(pool, 10)
        label = dict(COMMUNICATION_CATEGORIES)[selected_category]
    else:
        for cat_key, _ in COMMUNICATION_CATEGORIES:
            pool = CommunicationQuestion.query.filter_by(category=cat_key).all()
            if pool:
                take = min(per_category, len(pool))
                chosen.extend(random.sample(pool, take))
        label = "Written Communication Assessment"

    if not chosen:
        return None, "Communication question bank is empty. Please run seed_db.py first."

    assessment = Assessment(
        user_id=user_id,
        assessment_type="communication",
        skill_name=label,
        status="in_progress",
        total_questions=len(chosen),
        correct_answers=0,
        score_percentage=None,
        metadata_json=json.dumps({"category_filter": selected_category or "all"}),
    )
    db.session.add(assessment)
    db.session.flush()

    for idx, q in enumerate(chosen, start=1):
        db.session.add(
            AssessmentQuestion(
                assessment_id=assessment.id,
                question_source="communication",
                question_ref_id=q.id,
                category_or_skill=q.category,
                display_order=idx,
            )
        )

    db.session.commit()
    return assessment, ""


def _fetch_question_record(item: AssessmentQuestion):
    if item.question_source == "technical":
        return db.session.get(Question, item.question_ref_id)
    if item.question_source == "aptitude":
        return db.session.get(AptitudeQuestion, item.question_ref_id)
    if item.question_source == "communication":
        return db.session.get(CommunicationQuestion, item.question_ref_id)
    return None


def get_assessment_questions_for_display(assessment: Assessment, reveal_answers: bool = False) -> List[Dict]:
    """Return questions for rendering; NEVER exposes correct_option or explanation before submission."""
    answer_map = {
        ans.assessment_question_id: ans for ans in assessment.answers
    }
    output = []
    for item in assessment.items:
        q = _fetch_question_record(item)
        if not q:
            continue
        ans = answer_map.get(item.id)
        entry = {
            "aq_id": item.id,
            "order": item.display_order,
            "category_or_skill": item.category_or_skill,
            "passage": getattr(q, "passage", None),
            "question_text": q.question_text,
            "option_a": q.option_a,
            "option_b": q.option_b,
            "option_c": q.option_c,
            "option_d": q.option_d,
            "difficulty_level": q.difficulty_level,
            "selected_option": ans.selected_option if ans else None,
        }
        if reveal_answers and assessment.status == "completed":
            entry["correct_option"] = q.correct_option
            entry["explanation"] = q.explanation
            entry["is_correct"] = ans.is_correct if ans else False
        output.append(entry)
    return output


def submit_assessment(
    assessment: Assessment,
    form_answers: Dict[int, str],
    voice_feedback: Optional[Dict] = None,
) -> Assessment:
    """Evaluate submitted answers on the backend, compute exact percentages, and persist results."""
    if assessment.status == "completed":
        return assessment

    total = 0
    correct_total = 0
    category_stats: Dict[str, Dict[str, int]] = {}

    for item in assessment.items:
        q = _fetch_question_record(item)
        if not q:
            continue
        total += 1
        selected = (form_answers.get(item.id) or "").strip().upper()
        if selected not in {"A", "B", "C", "D"}:
            selected = None

        is_correct = selected is not None and selected == q.correct_option.upper()
        if is_correct:
            correct_total += 1

        cat_key = item.category_or_skill
        if cat_key not in category_stats:
            category_stats[cat_key] = {"total": 0, "correct": 0}
        category_stats[cat_key]["total"] += 1
        if is_correct:
            category_stats[cat_key]["correct"] += 1

        existing_ans = CandidateAnswer.query.filter_by(
            assessment_id=assessment.id, assessment_question_id=item.id
        ).first()
        if existing_ans:
            existing_ans.selected_option = selected
            existing_ans.is_correct = is_correct
        else:
            db.session.add(
                CandidateAnswer(
                    assessment_id=assessment.id,
                    assessment_question_id=item.id,
                    selected_option=selected,
                    is_correct=is_correct,
                )
            )

    overall_pct = _calculate_percentage(correct_total, total)
    now = datetime.now(timezone.utc)
    assessment.total_questions = total
    assessment.correct_answers = correct_total
    assessment.score_percentage = overall_pct
    assessment.status = "completed"
    assessment.completed_at = now

    try:
        meta = json.loads(assessment.metadata_json or "{}")
    except (TypeError, ValueError):
        meta = {}
    meta["category_breakdown"] = {
        k: {
            "total": v["total"],
            "correct": v["correct"],
            "score_percentage": _calculate_percentage(v["correct"], v["total"]),
        }
        for k, v in category_stats.items()
    }
    if voice_feedback:
        meta["voice_feedback"] = voice_feedback
    assessment.metadata_json = json.dumps(meta)

    # Save AssessmentScore rows per skill/category (handles single & combined technical tests cleanly)
    for cat_key, stats in category_stats.items():
        db.session.add(
            AssessmentScore(
                user_id=assessment.user_id,
                assessment_id=assessment.id,
                assessment_type=assessment.assessment_type,
                skill_or_category=cat_key,
                total_questions=stats["total"],
                correct_answers=stats["correct"],
                score_percentage=_calculate_percentage(stats["correct"], stats["total"]),
                completion_status="completed",
                assessed_at=now,
            )
        )

    db.session.commit()
    return assessment


def analyze_spoken_transcript(transcript: str, duration_seconds: float = 0.0) -> Dict:
    """Optional heuristic fluency/clarity feedback on a speech-to-text transcript.

    Never returns 0 penalty on failure; clearly marks as approximate feedback.
    """
    text = (transcript or "").strip()
    if not text:
        return {
            "available": False,
            "note": "No voice transcript provided. Optional voice practice does not penalize your written score.",
        }

    words = [w for w in text.split() if w.strip()]
    word_count = len(words)
    filler_words = {"um", "uh", "like", "actually", "basically", "literally", "er", "ah"}
    filler_count = sum(1 for w in words if w.lower().strip(".,!?") in filler_words)
    wpm = round((word_count / duration_seconds) * 60.0, 1) if duration_seconds > 1 else None

    if wpm is not None:
        if 110 <= wpm <= 160:
            pace_note = "Well-paced delivery (110–160 words/min)."
        elif wpm < 110:
            pace_note = "Slightly slow pace; try practicing smoother sentence transitions."
        else:
            pace_note = "Fast pace; pause briefly between key points for clarity."
    else:
        pace_note = "Pace could not be estimated accurately without recording duration."

    filler_ratio = (filler_count / word_count) * 100.0 if word_count > 0 else 0.0
    if filler_ratio <= 2:
        clarity_note = "Minimal filler words detected — clear phrasing."
    elif filler_ratio <= 6:
        clarity_note = "Moderate filler words detected; brief silent pauses sound more confident."
    else:
        clarity_note = "Frequent filler words detected; slow down slightly and rehearse key answers."

    return {
        "available": True,
        "word_count": word_count,
        "filler_count": filler_count,
        "estimated_wpm": wpm,
        "pace_feedback": pace_note,
        "clarity_feedback": clarity_note,
        "note": "Optional approximate feedback only; does not affect your written communication score or ML prediction penalty.",
    }


def get_candidate_score_summary(user_id: int) -> Dict:
    """Summarize latest completed scores WITHOUT treating unassessed skills as zero."""
    completed = (
        Assessment.query.filter_by(user_id=user_id, status="completed")
        .order_by(Assessment.completed_at.desc())
        .all()
    )

    skill_scores: Dict[str, Dict] = {}
    aptitude_latest: Optional[Assessment] = None
    communication_latest: Optional[Assessment] = None
    aptitude_categories: Dict[str, float] = {}
    communication_categories: Dict[str, float] = {}

    for a in completed:
        if a.assessment_type == "technical":
            try:
                meta = json.loads(a.metadata_json or "{}")
            except (TypeError, ValueError):
                meta = {}
            breakdown = meta.get("category_breakdown") or {}
            if breakdown:
                for skill_name, info in breakdown.items():
                    if skill_name not in skill_scores:
                        skill_scores[skill_name] = {
                            "assessment_id": a.id,
                            "score": info["score_percentage"],
                            "correct": info["correct"],
                            "total": info["total"],
                            "date": a.completed_at,
                        }
            elif a.skill_name and a.skill_name not in skill_scores:
                skill_scores[a.skill_name] = {
                    "assessment_id": a.id,
                    "score": a.score_percentage,
                    "correct": a.correct_answers,
                    "total": a.total_questions,
                    "date": a.completed_at,
                }
        elif a.assessment_type == "aptitude" and aptitude_latest is None:
            aptitude_latest = a
            try:
                meta = json.loads(a.metadata_json or "{}")
                for k, v in meta.get("category_breakdown", {}).items():
                    aptitude_categories[k] = v["score_percentage"]
            except (TypeError, ValueError):
                pass
        elif a.assessment_type == "communication" and communication_latest is None:
            communication_latest = a
            try:
                meta = json.loads(a.metadata_json or "{}")
                for k, v in meta.get("category_breakdown", {}).items():
                    communication_categories[k] = v["score_percentage"]
            except (TypeError, ValueError):
                pass

    # Overall technical score = average ONLY of actually completed technical assessments
    tech_values = [v["score"] for v in skill_scores.values() if v["score"] is not None]
    avg_technical = round(sum(tech_values) / len(tech_values), 2) if tech_values else None

    aptitude_score = aptitude_latest.score_percentage if aptitude_latest else None
    communication_score = communication_latest.score_percentage if communication_latest else None

    return {
        "skill_scores": skill_scores,
        "technical_score": avg_technical,
        "aptitude_score": aptitude_score,
        "aptitude_categories": aptitude_categories,
        "communication_score": communication_score,
        "communication_categories": communication_categories,
        "completed_count": len(completed),
        "history": completed,
    }
