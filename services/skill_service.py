"""Skill normalization, alias matching, dictionary search, and candidate skill management."""

import json
import re
from typing import Dict, List, Optional, Tuple
from database import db
from models import Skill, CandidateSkill, Question

# Display-friendly formatting map for canonical names when manually added
KNOWN_CANONICAL_CASES = {
    "html": "HTML",
    "html5": "HTML",
    "css": "CSS",
    "css3": "CSS",
    "sql": "SQL",
    "mysql": "MySQL",
    "postgresql": "PostgreSQL",
    "mongodb": "MongoDB",
    "sqlite": "SQLite",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "php": "PHP",
    "aws": "AWS",
    "gcp": "GCP",
    "api": "API",
    "rest api": "REST API",
    "vs code": "VS Code",
    "node.js": "Node.js",
    "express.js": "Express.js",
    "vue.js": "Vue.js",
    "react": "React",
    "reactjs": "React",
    "react.js": "React",
    "spring boot": "Spring Boot",
    "scikit-learn": "Scikit-learn",
    "sklearn": "Scikit-learn",
    "numpy": "NumPy",
    "pandas": "Pandas",
    "tensorflow": "TensorFlow",
    "github": "GitHub",
    "git": "Git",
    "c#": "C#",
    "c++": "C++",
    "c": "C",
    "python": "Python",
    "java": "Java",
    "django": "Django",
    "flask": "Flask",
    "docker": "Docker",
    "angular": "Angular",
    "bootstrap": "Bootstrap",
    "matplotlib": "Matplotlib",
    "tailwind css": "Tailwind CSS",
}


def normalize_skill_name(raw_name: str) -> str:
    """Normalize a skill name for case-insensitive matching and duplicate prevention."""
    cleaned = re.sub(r"\s+", " ", (raw_name or "").strip()).lower()
    return cleaned


def prettify_skill_name(raw_name: str) -> str:
    """Return a clean display name for a skill input."""
    cleaned = re.sub(r"\s+", " ", (raw_name or "").strip())
    norm = cleaned.lower()
    if norm in KNOWN_CANONICAL_CASES:
        return KNOWN_CANONICAL_CASES[norm]
    if len(cleaned) <= 4 and cleaned.isupper():
        return cleaned
    return cleaned.title() if cleaned.islower() else cleaned


def _build_term_pattern(term: str) -> re.Pattern:
    """Build a precise regex pattern handling special chars like C++, C#, Node.js, and short 'C'."""
    t = term.strip()
    escaped = re.escape(t)
    # Use non-alphanumeric boundaries so 'C++', 'C#', 'Node.js', and 'React' match accurately
    if t.lower() == "c":
        # Avoid matching standalone letters in prose like "C." or "Vitamin C" or "Objective-C"
        return re.compile(
            r"(?<![A-Za-z0-9_+#\-])C(?=\s*(?:[,;/|\)\]\n]|\b(?:language|programming)\b))",
        )
    if t.lower() == "c++":
        return re.compile(r"(?<![A-Za-z0-9_])c\+\+(?![A-Za-z0-9_+])", re.IGNORECASE)
    if t.lower() == "c#":
        return re.compile(r"(?<![A-Za-z0-9_])c#(?![A-Za-z0-9_#])", re.IGNORECASE)
    if t.lower() == "java":
        # Ensure 'Java' does not match 'JavaScript'
        return re.compile(r"(?<![A-Za-z0-9_])java(?![A-Za-z0-9_]|script)", re.IGNORECASE)
    if t.lower() == "git":
        # Ensure 'Git' does not match 'GitHub' or 'GitLab' or 'digital'
        return re.compile(r"(?<![A-Za-z0-9_])git(?![A-Za-z0-9_]|hub|lab)", re.IGNORECASE)
    if t.lower() == "sql":
        # Avoid matching MySQL/PostgreSQL/SQLite/NoSQL as plain 'SQL' unless standalone SQL appears
        return re.compile(
            r"(?<![A-Za-z0-9_])sql(?![A-Za-z0-9_]|ite)", re.IGNORECASE
        )
    return re.compile(rf"(?<![A-Za-z0-9_]){escaped}(?![A-Za-z0-9_])", re.IGNORECASE)


def extract_skills_from_text(text: str) -> List[Dict]:
    """Extract skills from resume text using DB skill dictionary, aliases, and accurate boundaries."""
    if not text or not text.strip():
        return []

    skills = Skill.query.all()
    found: Dict[int, Dict] = {}

    for skill in skills:
        terms = [skill.name]
        try:
            aliases = json.loads(skill.aliases_json or "[]")
            if isinstance(aliases, list):
                terms.extend(str(a) for a in aliases if str(a).strip())
        except (TypeError, ValueError):
            pass

        matched_term = None
        for term in terms:
            pattern = _build_term_pattern(term)
            if pattern.search(text):
                matched_term = term
                break

        if matched_term:
            found[skill.id] = {
                "skill_id": skill.id,
                "name": skill.name,
                "category": skill.category,
                "matched_term": matched_term,
                "has_question_bank": has_questions_for_skill(skill.id),
            }

    return sorted(found.values(), key=lambda x: (x["category"], x["name"]))


def has_questions_for_skill(skill_id: int) -> bool:
    """Return True if at least one technical MCQ exists in DB for this skill."""
    return Question.query.filter_by(skill_id=skill_id).count() > 0


def find_skill_by_name_or_alias(raw_name: str) -> Optional[Skill]:
    """Find an existing skill by normalized canonical name or alias."""
    norm = normalize_skill_name(raw_name)
    if not norm:
        return None

    direct = Skill.query.filter_by(normalized_name=norm).first()
    if direct:
        return direct

    for skill in Skill.query.all():
        try:
            aliases = [normalize_skill_name(a) for a in json.loads(skill.aliases_json or "[]")]
        except (TypeError, ValueError):
            aliases = []
        if norm in aliases:
            return skill
    return None


def get_or_create_skill(raw_name: str, category: str = "Other") -> Tuple[Optional[Skill], Optional[str]]:
    """Find an existing skill by name/alias or create a normalized custom skill."""
    cleaned = (raw_name or "").strip()
    if not cleaned:
        return None, "Skill name cannot be empty."
    if len(cleaned) > 80:
        return None, "Skill name must be 80 characters or fewer."
    if not re.match(r"^[A-Za-z0-9\s\.\+#\-/_()]+$", cleaned):
        return None, "Skill name contains unsupported characters."

    existing = find_skill_by_name_or_alias(cleaned)
    if existing:
        return existing, None

    display_name = prettify_skill_name(cleaned)
    norm = normalize_skill_name(display_name)
    new_skill = Skill(
        name=display_name,
        normalized_name=norm,
        category=category or "Custom / Added",
        aliases_json="[]",
        has_question_bank=False,
    )
    db.session.add(new_skill)
    db.session.flush()
    return new_skill, None


def add_skill_to_candidate(
    user_id: int,
    raw_name: str,
    source: str = "manual",
    is_confirmed: bool = True,
) -> Tuple[Optional[CandidateSkill], str, bool]:
    """Add a skill to a candidate with duplicate prevention.

    Returns: (CandidateSkill | None, message, is_created)
    """
    skill, err = get_or_create_skill(raw_name)
    if err or skill is None:
        return None, err or "Invalid skill name.", False

    existing = CandidateSkill.query.filter_by(user_id=user_id, skill_id=skill.id).first()
    if existing:
        if source == "manual" and existing.source == "resume":
            existing.source = "both"
            existing.is_confirmed = True
            db.session.commit()
            return existing, f"{skill.name} is already on your list and has been confirmed.", False
        if source == "resume" and existing.source == "manual":
            existing.source = "both"
            db.session.commit()
            return existing, f"{skill.name} already added.", False
        return existing, f"{skill.name} is already in your selected skills.", False

    cs = CandidateSkill(
        user_id=user_id,
        skill_id=skill.id,
        source=source,
        is_confirmed=is_confirmed,
        is_selected_for_assessment=True,
    )
    db.session.add(cs)
    db.session.commit()
    return cs, f"Added {skill.name}.", True


def search_skills(query: str, limit: int = 15) -> List[Dict]:
    """Search skills by name or alias for dynamic autocomplete."""
    q_norm = normalize_skill_name(query)
    all_skills = Skill.query.order_by(Skill.category, Skill.name).all()
    results = []
    for skill in all_skills:
        try:
            aliases = json.loads(skill.aliases_json or "[]")
        except (TypeError, ValueError):
            aliases = []
        haystack = [skill.normalized_name] + [normalize_skill_name(a) for a in aliases]
        if not q_norm or any(q_norm in h for h in haystack):
            q_count = Question.query.filter_by(skill_id=skill.id).count()
            results.append(
                {
                    "id": skill.id,
                    "name": skill.name,
                    "category": skill.category,
                    "has_question_bank": q_count > 0,
                    "question_count": q_count,
                }
            )
            if len(results) >= limit:
                break
    return results


def get_candidate_skills_detailed(user_id: int) -> List[Dict]:
    """Return a candidate's skills enriched with question bank availability."""
    rows = (
        db.session.query(CandidateSkill, Skill)
        .join(Skill, CandidateSkill.skill_id == Skill.id)
        .filter(CandidateSkill.user_id == user_id)
        .order_by(Skill.category, Skill.name)
        .all()
    )
    items = []
    for cs, skill in rows:
        q_count = Question.query.filter_by(skill_id=skill.id).count()
        items.append(
            {
                "candidate_skill_id": cs.id,
                "skill_id": skill.id,
                "name": skill.name,
                "category": skill.category,
                "source": cs.source,
                "is_confirmed": cs.is_confirmed,
                "is_selected_for_assessment": cs.is_selected_for_assessment,
                "has_question_bank": q_count > 0,
                "question_count": q_count,
            }
        )
    return items
