"""Optional configurable LLM API question generator for skills not in the local question bank.

Reads LLM_API_KEY, LLM_API_URL, LLM_MODEL from app config / environment variables.
Strictly validates generated MCQs and answer keys before storing.
Never fabricates fake questions if the API is unavailable.
"""

import json
import re
from typing import Dict, List, Tuple
import requests
from flask import current_app
from database import db
from models import Question, Skill


def is_llm_configured() -> bool:
    return bool((current_app.config.get("LLM_API_KEY") or "").strip())


def validate_generated_mcq(item: Dict) -> Tuple[bool, str]:
    """Validate structure, distinct options, and valid answer key of a generated MCQ."""
    if not isinstance(item, dict):
        return False, "Item is not an object."

    q_text = str(item.get("question_text", "")).strip()
    opt_a = str(item.get("option_a", "")).strip()
    opt_b = str(item.get("option_b", "")).strip()
    opt_c = str(item.get("option_c", "")).strip()
    opt_d = str(item.get("option_d", "")).strip()
    correct = str(item.get("correct_option", "")).strip().upper()
    explanation = str(item.get("explanation", "")).strip()

    if len(q_text) < 10:
        return False, "Question text is too short."
    options = [opt_a, opt_b, opt_c, opt_d]
    if any(len(o) == 0 for o in options):
        return False, "All four options must be non-empty."
    if len({o.lower() for o in options}) < 4:
        return False, "All four options must be distinct."
    if correct not in {"A", "B", "C", "D"}:
        return False, "correct_option must be A, B, C, or D."
    if len(explanation) < 5:
        return False, "Explanation is missing."
    return True, ""


def generate_questions_for_skill(skill: Skill, count: int = 5) -> Tuple[bool, str, int]:
    """Attempt to generate beginner MCQs for an unseeded skill via the configured LLM API.

    Returns: (success, message, added_count)
    """
    api_key = (current_app.config.get("LLM_API_KEY") or "").strip()
    api_url = (current_app.config.get("LLM_API_URL") or "").strip()
    model = (current_app.config.get("LLM_MODEL") or "gpt-4o-mini").strip()
    timeout = int(current_app.config.get("LLM_TIMEOUT_SECONDS", 25))

    if not api_key:
        return (
            False,
            f"Questions are not yet available for '{skill.name}'. "
            "No LLM API key is configured in environment variables (LLM_API_KEY).",
            0,
        )

    prompt = (
        f"Generate {count} accurate beginner/fresher-level multiple-choice questions strictly "
        f"about the technical skill '{skill.name}'. Return ONLY a valid JSON array where each "
        "object has exact keys: question_text, option_a, option_b, option_c, option_d, "
        "correct_option (one of 'A','B','C','D'), explanation, difficulty_level ('beginner' or 'intermediate')."
    )

    try:
        resp = requests.post(
            api_url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You generate verified technical interview MCQs as strict JSON arrays.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
            },
            timeout=timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
        raw_content = payload["choices"][0]["message"]["content"]
    except Exception as exc:
        return (
            False,
            f"Could not reach the configured LLM API to generate questions for '{skill.name}'. "
            f"Questions are not yet available for this skill. ({type(exc).__name__})",
            0,
        )

    # Strip optional markdown code fences
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_content.strip(), flags=re.IGNORECASE)
    try:
        items = json.loads(cleaned)
    except ValueError:
        return (
            False,
            f"The LLM response for '{skill.name}' was not valid JSON, so no questions were saved.",
            0,
        )

    if not isinstance(items, list):
        return (
            False,
            f"The LLM response for '{skill.name}' did not return a question list.",
            0,
        )

    added = 0
    for item in items:
        ok, _ = validate_generated_mcq(item)
        if not ok:
            continue
        q_text = item["question_text"].strip()
        if Question.query.filter_by(skill_id=skill.id, question_text=q_text).first():
            continue
        db.session.add(
            Question(
                skill_id=skill.id,
                question_text=q_text,
                option_a=item["option_a"].strip(),
                option_b=item["option_b"].strip(),
                option_c=item["option_c"].strip(),
                option_d=item["option_d"].strip(),
                correct_option=item["correct_option"].strip().upper(),
                explanation=item["explanation"].strip(),
                difficulty_level=item.get("difficulty_level", "beginner").strip().lower()
                if str(item.get("difficulty_level", "")).strip().lower()
                in {"beginner", "intermediate", "advanced"}
                else "beginner",
                source="llm_generated",
            )
        )
        added += 1

    if added > 0:
        skill.has_question_bank = True
        db.session.commit()
        return True, f"Generated and validated {added} question(s) for '{skill.name}'.", added

    return (
        False,
        f"Generated questions for '{skill.name}' failed validation checks and were discarded.",
        0,
    )
