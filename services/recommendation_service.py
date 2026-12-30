"""Dynamic improvement suggestions generator based on actual candidate scores."""

import json
from typing import Dict, List
from database import db
from models import CandidateProfile, Recommendation
from services.assessment_service import get_candidate_score_summary
from services.profile_service import parse_json_list

SKILL_ADVICE = {
    "java": (
        "Strengthen Java fundamentals, OOP concepts, and coding practice.",
        [
            "Review OOP pillars: encapsulation, inheritance, polymorphism, and abstraction.",
            "Practice Collections (List, Set, Map), String immutability, and exception handling.",
            "Solve 15–20 fresher-level Java coding problems on arrays and strings.",
        ],
    ),
    "python": (
        "Build fluency in core Python data structures and scripting.",
        [
            "Practice lists, tuples, dictionaries, sets, and list comprehensions.",
            "Write small CLI or Flask scripts using functions, modules, and try/except.",
            "Review OOP basics (__init__, inheritance) and virtual environments.",
        ],
    ),
    "javascript": (
        "Solidify JavaScript ES6+, DOM manipulation, and asynchronous patterns.",
        [
            "Revise let/const, closures, strict equality (===), and array methods (map/filter/reduce).",
            "Practice Promises, async/await, and fetch() error handling.",
            "Build a small interactive form or dashboard widget using vanilla JS.",
        ],
    ),
    "html": (
        "Focus on semantic HTML5 structure, forms, and accessibility.",
        [
            "Use semantic tags (<header>, <nav>, <main>, <section>, <footer>) correctly.",
            "Practice accessible form markup with labels, required attributes, and input types.",
            "Always include alt text on images and a responsive viewport meta tag.",
        ],
    ),
    "css": (
        "Practice modern CSS layout systems and responsive design.",
        [
            "Master the CSS Box Model, specificity rules, and positioning.",
            "Build responsive cards and navbars using Flexbox and CSS Grid.",
            "Practice @media queries and relative units (rem, %, vh/vw).",
        ],
    ),
    "react": (
        "Strengthen React component architecture, props/state flow, and Hooks.",
        [
            "Practice JSX syntax, className, and rendering lists with stable unique keys.",
            "Build small widgets with useState, useEffect, and controlled form inputs.",
            "Review how the Virtual DOM reconciles updates efficiently.",
        ],
    ),
    "sql": (
        "Practice JOINs, GROUP BY, HAVING, and relational database design.",
        [
            "Write queries using INNER/LEFT JOIN across normalized multi-table schemas.",
            "Distinguish WHERE (row filter) from HAVING (group filter) with aggregates.",
            "Learn PRIMARY KEY, FOREIGN KEY constraints, indexing basics, and normalization.",
        ],
    ),
    "node.js": (
        "Review Node.js runtime fundamentals, Express middleware, and REST APIs.",
        [
            "Understand non-blocking event-driven I/O, npm, and package.json scripts.",
            "Build a small Express CRUD API with proper HTTP status codes (200/201/404/500).",
            "Practice using built-in modules like fs, path, and process.env securely.",
        ],
    ),
}

APTITUDE_ADVICE = {
    "logical_reasoning": (
        "Practice pattern recognition, syllogisms, and deductive reasoning.",
        [
            "Solve daily number/letter series and coding-decoding puzzles.",
            "Practice seating arrangements, directions, and blood-relation problems.",
        ],
    ),
    "numerical_ability": (
        "Refresh core quantitative aptitude formulas and mental math.",
        [
            "Drill percentages, ratios, averages, profit/loss, and time-speed-distance.",
            "Practice timed 15-question quantitative sets to boost accuracy under pressure.",
        ],
    ),
    "verbal_reasoning": (
        "Improve synonyms, antonyms, analogies, and logical deduction.",
        [
            "Read short technical articles daily and summarize the key argument in two lines.",
            "Practice analogy and statement-conclusion exercises.",
        ],
    ),
    "problem_solving": (
        "Sharpen structured step-by-step problem decomposition.",
        [
            "Break complex problems into smaller inputs, constraints, and edge cases.",
            "Practice time-and-work and basic algorithmic thinking problems.",
        ],
    ),
}

COMM_ADVICE = {
    "grammar": (
        "Review core workplace English grammar rules.",
        [
            "Revise subject-verb agreement, tenses, prepositions, articles, and conditionals.",
            "Complete short daily fill-in-the-blank grammar quizzes.",
        ],
    ),
    "vocabulary": (
        "Expand clear, concise professional vocabulary.",
        [
            "Learn 5 workplace-relevant words per day with example sentences.",
            "Replace vague phrases ('very important') with precise words ('crucial').",
        ],
    ),
    "sentence_correction": (
        "Practice eliminating redundancy, punctuation errors, and tense mismatches.",
        [
            "Proofread your own emails and project descriptions aloud to spot awkward phrasing.",
            "Watch out for uncountable nouns (e.g., information) and double comparatives.",
        ],
    ),
    "reading_comprehension": (
        "Build active reading habits for technical documentation and specs.",
        [
            "Read short passages and identify the main point plus 2 supporting facts.",
            "Practice summarizing requirement documents without missing constraints.",
        ],
    ),
}


def generate_and_save_recommendations(user_id: int) -> List[Recommendation]:
    """Refresh and persist candidate-specific improvement recommendations from real DB data."""
    summary = get_candidate_score_summary(user_id)
    profile = CandidateProfile.query.filter_by(user_id=user_id).first()

    # Replace previous recommendations so suggestions always reflect latest scores
    Recommendation.query.filter_by(user_id=user_id).delete()

    recs: List[Recommendation] = []

    def add_rec(category, topic, score, priority, title, text, items):
        r = Recommendation(
            user_id=user_id,
            category=category,
            topic=topic,
            current_score=score,
            priority=priority,
            title=title,
            suggestion_text=text,
            action_items_json=json.dumps(items),
        )
        db.session.add(r)
        recs.append(r)

    # 1. Technical skill-wise suggestions
    for skill_name, info in summary["skill_scores"].items():
        score = info["score"]
        key = skill_name.lower()
        base_text, actions = SKILL_ADVICE.get(
            key,
            (
                f"Continue practicing core concepts and hands-on exercises in {skill_name}.",
                [
                    f"Revisit fundamental concepts and documentation for {skill_name}.",
                    f"Build a small demo project applying {skill_name}.",
                ],
            ),
        )
        if score < 50:
            add_rec(
                "technical",
                skill_name,
                score,
                "high",
                f"Priority Improvement: {skill_name} ({score:.0f}%)",
                f"Your {skill_name} score is below 50%. {base_text}",
                actions,
            )
        elif score < 75:
            add_rec(
                "technical",
                skill_name,
                score,
                "medium",
                f"Strengthen {skill_name} ({score:.0f}%)",
                f"You have a working foundation in {skill_name}. Push toward 80%+ by closing minor gaps. {base_text}",
                actions,
            )
        else:
            add_rec(
                "technical",
                skill_name,
                score,
                "low",
                f"Strength Area: {skill_name} ({score:.0f}%)",
                f"Great performance in {skill_name}! Keep it sharp for technical interviews.",
                [
                    f"Practice explaining your {skill_name} design choices concisely.",
                    f"Add a measurable {skill_name} project highlight to your resume.",
                ],
            )

    if not summary["skill_scores"]:
        add_rec(
            "technical",
            "Technical Assessment",
            None,
            "info",
            "Complete at least one technical skill assessment",
            "You have not completed a technical assessment yet. Unassessed skills are not treated as zero — take a quiz to get personalized skill recommendations.",
            [
                "Go to Skill Selection and confirm your core technologies.",
                "Take assessments for skills with an available question bank.",
            ],
        )

    # 2. Aptitude suggestions
    if summary["aptitude_score"] is None:
        add_rec(
            "aptitude",
            "Aptitude Assessment",
            None,
            "info",
            "Take the Aptitude Assessment",
            "Complete the aptitude test covering logical, numerical, verbal, and problem-solving skills to unlock targeted tips and placement prediction.",
            ["Start the Aptitude Assessment from the sidebar or dashboard."],
        )
    else:
        apt_score = summary["aptitude_score"]
        if apt_score < 50:
            add_rec(
                "aptitude",
                "Overall Aptitude",
                apt_score,
                "high",
                f"Priority Improvement: Aptitude ({apt_score:.0f}%)",
                "Your overall aptitude score is below 50%. Consistent daily practice in logical reasoning and numerical exercises will raise this quickly.",
                [
                    "Dedicate 25 minutes daily to mixed logical and quantitative drills.",
                    "Review incorrect answers from your latest attempt and rework them step by step.",
                ],
            )
        elif apt_score < 75:
            add_rec(
                "aptitude",
                "Overall Aptitude",
                apt_score,
                "medium",
                f"Level Up Your Aptitude ({apt_score:.0f}%)",
                "Solid aptitude baseline. Focus on weaker subcategories to become interview-ready.",
                ["Practice timed mixed aptitude quizzes twice a week."],
            )
        else:
            add_rec(
                "aptitude",
                "Overall Aptitude",
                apt_score,
                "low",
                f"Strength Area: Aptitude ({apt_score:.0f}%)",
                "Strong aptitude score! Maintain speed and accuracy with occasional timed practice.",
                ["Continue light revision before placement drives."],
            )

        for cat_key, cat_score in summary["aptitude_categories"].items():
            if cat_score < 60 and cat_key in APTITUDE_ADVICE:
                txt, acts = APTITUDE_ADVICE[cat_key]
                label = cat_key.replace("_", " ").title()
                add_rec(
                    "aptitude",
                    label,
                    cat_score,
                    "high" if cat_score < 50 else "medium",
                    f"Focus Area: {label} ({cat_score:.0f}%)",
                    txt,
                    acts,
                )

    # 3. Communication suggestions
    if summary["communication_score"] is None:
        add_rec(
            "communication",
            "Communication Assessment",
            None,
            "info",
            "Take the Communication Assessment",
            "Complete the written communication assessment (grammar, vocabulary, sentence correction, reading comprehension) for feedback and placement prediction.",
            ["Open the Communication Assessment page and submit your written test."],
        )
    else:
        comm_score = summary["communication_score"]
        if comm_score < 50:
            add_rec(
                "communication",
                "Overall Communication",
                comm_score,
                "high",
                f"Priority Improvement: Communication ({comm_score:.0f}%)",
                "Your written communication score is below 50%. Practice grammar fundamentals, vocabulary, and concise professional writing.",
                [
                    "Revise core grammar rules (subject-verb agreement, tenses, prepositions).",
                    "Write short project summaries and check clarity and sentence flow.",
                    "Try the optional voice practice tool to build speaking confidence.",
                ],
            )
        elif comm_score < 75:
            add_rec(
                "communication",
                "Overall Communication",
                comm_score,
                "medium",
                f"Polish Communication Skills ({comm_score:.0f}%)",
                "Good written foundation. Focus on sentence precision and reading comprehension.",
                ["Practice explaining your projects aloud in 60 seconds using the STAR method."],
            )
        else:
            add_rec(
                "communication",
                "Overall Communication",
                comm_score,
                "low",
                f"Strength Area: Communication ({comm_score:.0f}%)",
                "Strong written communication score! Keep practicing clear spoken answers for HR interviews.",
                ["Rehearse behavioral interview stories clearly and concisely."],
            )

        for cat_key, cat_score in summary["communication_categories"].items():
            if cat_score < 60 and cat_key in COMM_ADVICE:
                txt, acts = COMM_ADVICE[cat_key]
                label = cat_key.replace("_", " ").title()
                add_rec(
                    "communication",
                    label,
                    cat_score,
                    "high" if cat_score < 50 else "medium",
                    f"Focus Area: {label} ({cat_score:.0f}%)",
                    txt,
                    acts,
                )

    # 4. Profile / Experience suggestions (self-reported)
    if profile:
        if profile.academic_percentage is None:
            add_rec(
                "profile",
                "Academic Details",
                None,
                "info",
                "Add Your Academic Percentage / CGPA",
                "Your academic percentage or CGPA is required to generate an estimated placement prediction.",
                ["Open Candidate Profile and enter your degree, college, and CGPA/percentage."],
            )
        projects = parse_json_list(profile.projects_json)
        internships = parse_json_list(profile.internships_json)
        if len(projects) < 2:
            add_rec(
                "profile",
                "Projects",
                None,
                "medium",
                "Add More Hands-On Projects",
                "Practical projects give interviewers concrete topics to discuss and demonstrate applied skills.",
                [
                    "Build and document at least 2 complete projects with READMEs and live/GitHub links.",
                    "Record your projects inside the Candidate Profile page.",
                ],
            )
        if len(internships) == 0:
            add_rec(
                "profile",
                "Internships",
                None,
                "medium",
                "Gain Internship or Open-Source Experience",
                "No self-reported internships are listed yet. Real-world exposure strengthens fresher profiles.",
                [
                    "Apply for short-term internships, virtual simulations, or contribute to open-source repositories.",
                ],
            )

    db.session.commit()
    return recs
