"""Idempotent database initialization and question-bank seeding script.

Run directly:
    python seed_db.py
"""

import json
import re
from database import db
from models import (
    Skill,
    Question,
    AptitudeQuestion,
    CommunicationQuestion,
)
from seed_data_skills_tech import SKILLS_SEED, TECHNICAL_QUESTIONS_SEED
from seed_data_extra_skills import EXTRA_TECHNICAL_QUESTIONS_SEED
from seed_data_aptitude_comm import (
    APTITUDE_QUESTIONS_SEED,
    COMMUNICATION_QUESTIONS_SEED,
)

ALL_TECHNICAL_QUESTIONS_SEED = {
    **TECHNICAL_QUESTIONS_SEED,
    **EXTRA_TECHNICAL_QUESTIONS_SEED,
}


def normalize_skill_name(raw_name: str) -> str:
    """Normalize a skill name for case-insensitive duplicate prevention."""
    cleaned = re.sub(r"\s+", " ", (raw_name or "").strip()).lower()
    return cleaned


def _rotate_options(q: dict, shift: int) -> tuple[str, str, str, str, str]:
    """Deterministically rotate A/B/C/D positions so correct answers are evenly distributed."""
    letters = ["A", "B", "C", "D"]
    opts = [q["option_a"], q["option_b"], q["option_c"], q["option_d"]]
    orig_correct_idx = letters.index(q["correct_option"].upper())
    correct_text = opts[orig_correct_idx]
    shift = shift % 4
    rotated = opts[shift:] + opts[:shift]
    new_correct_letter = letters[rotated.index(correct_text)]
    return rotated[0], rotated[1], rotated[2], rotated[3], new_correct_letter


def seed_all() -> dict:
    """Seed skills, technical MCQs, aptitude MCQs, and communication MCQs idempotently."""
    counts = {
        "skills_added": 0,
        "technical_questions_added": 0,
        "aptitude_questions_added": 0,
        "communication_questions_added": 0,
    }

    # 1. Seed skills dictionary
    skill_map = {}
    for entry in SKILLS_SEED:
        norm = normalize_skill_name(entry["name"])
        existing = Skill.query.filter_by(normalized_name=norm).first()
        has_bank = entry["name"] in ALL_TECHNICAL_QUESTIONS_SEED
        if existing is None:
            skill = Skill(
                name=entry["name"],
                normalized_name=norm,
                category=entry["category"],
                aliases_json=json.dumps(entry.get("aliases", [])),
                has_question_bank=has_bank,
            )
            db.session.add(skill)
            db.session.flush()
            skill_map[entry["name"]] = skill
            counts["skills_added"] += 1
        else:
            existing.category = entry["category"]
            existing.aliases_json = json.dumps(entry.get("aliases", []))
            if has_bank:
                existing.has_question_bank = True
            skill_map[entry["name"]] = existing

    # 2. Seed technical MCQs across ALL 36 dictionary skills
    for skill_name, q_list in ALL_TECHNICAL_QUESTIONS_SEED.items():
        skill = skill_map.get(skill_name)
        if not skill:
            continue
        for idx, q in enumerate(q_list):
            exists = Question.query.filter_by(
                skill_id=skill.id, question_text=q["question_text"]
            ).first()
            if exists is None:
                if skill_name in EXTRA_TECHNICAL_QUESTIONS_SEED:
                    oa, ob, oc, od, correct_opt = _rotate_options(q, (idx + len(skill_name)) % 4)
                else:
                    oa, ob, oc, od, correct_opt = (
                        q["option_a"],
                        q["option_b"],
                        q["option_c"],
                        q["option_d"],
                        q["correct_option"].upper(),
                    )
                db.session.add(
                    Question(
                        skill_id=skill.id,
                        question_text=q["question_text"],
                        option_a=oa,
                        option_b=ob,
                        option_c=oc,
                        option_d=od,
                        correct_option=correct_opt,
                        explanation=q.get("explanation", ""),
                        difficulty_level=q.get("difficulty_level", "beginner"),
                        source="seeded",
                    )
                )
                counts["technical_questions_added"] += 1

        skill.has_question_bank = True

    # 3. Seed aptitude MCQs (10 per category)
    for q in APTITUDE_QUESTIONS_SEED:
        exists = AptitudeQuestion.query.filter_by(
            category=q["category"], question_text=q["question_text"]
        ).first()
        if exists is None:
            db.session.add(
                AptitudeQuestion(
                    category=q["category"],
                    question_text=q["question_text"],
                    option_a=q["option_a"],
                    option_b=q["option_b"],
                    option_c=q["option_c"],
                    option_d=q["option_d"],
                    correct_option=q["correct_option"].upper(),
                    explanation=q.get("explanation", ""),
                    difficulty_level=q.get("difficulty_level", "beginner"),
                )
            )
            counts["aptitude_questions_added"] += 1

    # 4. Seed communication MCQs (10 per category)
    for q in COMMUNICATION_QUESTIONS_SEED:
        exists = CommunicationQuestion.query.filter_by(
            category=q["category"], question_text=q["question_text"]
        ).first()
        if exists is None:
            db.session.add(
                CommunicationQuestion(
                    category=q["category"],
                    passage=q.get("passage"),
                    question_text=q["question_text"],
                    option_a=q["option_a"],
                    option_b=q["option_b"],
                    option_c=q["option_c"],
                    option_d=q["option_d"],
                    correct_option=q["correct_option"].upper(),
                    explanation=q.get("explanation", ""),
                    difficulty_level=q.get("difficulty_level", "beginner"),
                )
            )
            counts["communication_questions_added"] += 1

    db.session.commit()
    return counts


if __name__ == "__main__":
    from app import create_app

    app = create_app()
    with app.app_context():
        db.create_all()
        result = seed_all()
        print("Seeding complete:", result)
