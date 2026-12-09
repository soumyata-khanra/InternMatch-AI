import re
import io

import fitz
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


# -------------------------------------------------
# SKILL DATABASE
# -------------------------------------------------

SKILLS = [
    "Python", "Java", "C", "C++", "C#", "JavaScript",
    "HTML", "CSS", "React", "Node.js", "Flask", "Django",
    "SQL", "MySQL", "MongoDB", "PostgreSQL",
    "Machine Learning", "Deep Learning", "Artificial Intelligence",
    "Data Science", "Data Analysis", "Pandas", "NumPy",
    "TensorFlow", "PyTorch", "Scikit-learn",
    "Statistics", "Excel", "Power BI", "Tableau",
    "Data Visualization", "NLP", "Computer Vision",
    "Git", "GitHub", "Linux", "AWS", "Azure", "Docker",
    "Kubernetes", "Networking", "Cybersecurity",
    "Figma", "UI Design", "UX Design", "Prototyping",
    "Android", "Kotlin", "Swift", "PHP", "REST API",
    "Communication", "Problem Solving", "DSA"
]


ALIASES = {
    "ml": "Machine Learning",
    "ai": "Artificial Intelligence",
    "js": "JavaScript",
    "py": "Python",
    "sklearn": "Scikit-learn",
    "powerbi": "Power BI",
    "nodejs": "Node.js",
    "reactjs": "React",
    "nlp": "NLP",
    "cv": "Computer Vision"
}


def normalise_skill(skill):
    skill = str(skill).strip()

    if not skill:
        return ""

    key = re.sub(r"[^a-z0-9+#]", "", skill.lower())

    if key in ALIASES:
        return ALIASES[key]

    for known in SKILLS:
        known_key = re.sub(
            r"[^a-z0-9+#]", "", known.lower()
        )

        if key == known_key:
            return known

    return skill.title()


# -------------------------------------------------
# RESUME TEXT EXTRACTION
# -------------------------------------------------

def extract_text_from_pdf(data):
    try:
        document = fitz.open(
            stream=data,
            filetype="pdf"
        )

        pages = []

        for page in document:
            pages.append(page.get_text())

        document.close()

        return "\n".join(pages)

    except Exception:
        raise ValueError(
            "Unable to read the PDF resume."
        )


# -------------------------------------------------
# AUTOMATIC SKILL EXTRACTION
# -------------------------------------------------

def extract_skills(text):
    text = str(text).lower()

    found = []

    for skill in SKILLS:

        pattern = (
            r"(?<![a-z0-9])"
            + re.escape(skill.lower())
            + r"(?![a-z0-9])"
        )

        if re.search(pattern, text):
            found.append(skill)

    # Check common abbreviations
    for alias, actual in ALIASES.items():

        pattern = (
            r"(?<![a-z0-9])"
            + re.escape(alias)
            + r"(?![a-z0-9])"
        )

        if re.search(pattern, text):
            if actual not in found:
                found.append(actual)

    return found


# -------------------------------------------------
# TEXT SIMILARITY USING TF-IDF
# -------------------------------------------------

def text_similarity(student_text, internship_text):

    try:
        vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2)
        )

        vectors = vectorizer.fit_transform([
            student_text,
            internship_text
        ])

        score = cosine_similarity(
            vectors[0:1],
            vectors[1:2]
        )[0][0]

        return float(score * 100)

    except (ValueError, ZeroDivisionError):
        return 0.0


# -------------------------------------------------
# ELIGIBILITY CHECK
# -------------------------------------------------

def check_eligibility(user, internship):

    year_ok = (
        int(user.get("year", 3))
        >= int(internship.get("min_year", 2))
    )

    branches = internship.get("branches", ["ALL"])

    if isinstance(branches, str):
        branches = branches.replace(",", ";").split(";")

    branches = [
        x.strip().upper()
        for x in branches
    ]

    student_branch = str(
        user.get("branch", "CSE")
    ).upper()

    branch_ok = (
        "ALL" in branches
        or student_branch in branches
    )

    return year_ok and branch_ok


# -------------------------------------------------
# PREFERENCE MATCHING
# -------------------------------------------------

def preference_score(profile, internship):

    scores = []

    domain = profile.get("domain", "")
    mode = profile.get("mode", "")
    location = profile.get("location", "")

    if domain:
        scores.append(
            100 if domain.lower() == internship["domain"].lower()
            else 30
        )

    if mode:
        scores.append(
            100 if mode.lower() == internship["mode"].lower()
            else 30
        )

    if location:
        job_location = internship["location"].lower()

        scores.append(
            100 if (
                location.lower() in job_location
                or "india" in job_location
            )
            else 40
        )

    duration = int(profile.get("duration_months", 0))

    if duration:
        job_duration = int(internship["duration_months"])

        scores.append(
            100 if job_duration <= duration
            else 40
        )

    stipend = int(profile.get("min_stipend", 0))

    if stipend:
        job_stipend = int(internship["stipend"])

        scores.append(
            100 if job_stipend >= stipend
            else 30
        )

    return sum(scores) / len(scores) if scores else 100
SKILL_ROADMAPS = {
    "python": ["Learn syntax, loops & functions", "Practice lists, dicts & OOP", "Build 1 small CLI or script"],
    "sql": ["Learn SELECT, WHERE & ORDER BY", "Practice JOINs & GROUP BY", "Write 5 queries on sample tables"],
    "git": ["Learn git init, add & commit", "Practice branching & merging", "Push a project to GitHub"],
    "flask": ["Set up a basic Flask app & routes", "Render HTML with Jinja2 templates", "Connect a form to SQLite"],
    "machine learning": ["Learn NumPy & Pandas basics", "Train a model with scikit-learn", "Evaluate accuracy on a dataset"],
}


def build_learning_plan(missing_skills):
    plan = []
    for skill in missing_skills:
        steps = SKILL_ROADMAPS.get(
            skill.lower(),
            [
                f"Learn core {skill} concepts",
                f"Follow a short {skill} tutorial",
                f"Build a mini project using {skill}",
            ],
        )
        plan.append({"skill": skill, "steps": steps})
    return plan

# -------------------------------------------------
# INTERNSHIP MATCH CALCULATION
# -------------------------------------------------


def calculate_match(user, profile, internship, action=None):

    student_skills = {
        normalise_skill(s).lower()
        for s in profile.get("skills", [])
    }

    required_skills = [
        normalise_skill(s)
        for s in internship.get("required_skills", [])
    ]

    required_set = {
        s.lower() for s in required_skills
    }

    matched = [
        s for s in required_skills
        if s.lower() in student_skills
    ]

    missing = [
        s for s in required_skills
        if s.lower() not in student_skills
    ]

    if required_skills:
        skill_score = (
            len(matched) / len(required_skills)
        ) * 100
    else:
        skill_score = 0

    student_text = " ".join(
        profile.get("skills", [])
    )

    student_text += " " + profile.get("domain", "")

    internship_text = (
        internship.get("title", "") + " "
        + internship.get("domain", "") + " "
        + internship.get("description", "") + " "
        + " ".join(required_skills)
    )

    semantic_score = text_similarity(
        student_text,
        internship_text
    )

    pref_score = preference_score(
        profile,
        internship
    )

    final_score = (
        0.40 * skill_score
        + 0.40 * semantic_score
        + 0.20 * pref_score
    )

    # Slightly reduce previously rejected recommendations
    if action == "not_interested":
        final_score *= 0.75

    final_score = round(
        max(0, min(100, final_score))
    )

    return {
        "match_percent": final_score,
        "matched_skills": matched,
        "missing_skills": missing,
        "learning_plan": build_learning_plan(missing),
        "skill_score": round(skill_score, 2),
        "semantic_score": round(semantic_score, 2),
        "preference_score": round(pref_score, 2),
        "eligible": check_eligibility(user, internship),
        "action": action
    }


# -------------------------------------------------
# RECOMMENDATION ENGINE
# -------------------------------------------------

def recommend(
    user,
    profile,
    internships,
    feedback=None,
    filters=None,
    top_n=12
):

    feedback = feedback or {}
    filters = filters or {}

    results = []
    hidden = 0

    for internship in internships:

        if not check_eligibility(user, internship):
            hidden += 1
            continue

        # Apply dashboard filters
        if filters.get("domain"):
            if internship["domain"] != filters["domain"]:
                continue

        if filters.get("mode"):
            if internship["mode"] != filters["mode"]:
                continue

        if filters.get("max_duration"):
            if internship["duration_months"] > int(
                filters["max_duration"]
            ):
                continue

        if filters.get("min_stipend"):
            if internship["stipend"] < int(
                filters["min_stipend"]
            ):
                continue

        action = feedback.get(internship["id"])

        if action == "not_interested":
            continue

        result = calculate_match(
            user,
            profile,
            internship,
            action
        )

        result.update(internship)

        results.append(result)

    results.sort(
        key=lambda x: x["match_percent"],
        reverse=True
    )

    return results[:top_n], hidden


# -------------------------------------------------
# EXPLANATION AND SKILL GAP ANALYSIS
# -------------------------------------------------

def explain(user, profile, internship, internships, feedback):

    action = feedback.get(internship["id"])

    result = calculate_match(
        user,
        profile,
        internship,
        action
    )

    matched = result["matched_skills"]
    missing = result["missing_skills"]

    if matched:
        reason = (
            "This internship matches your existing skills: "
            + ", ".join(matched)
            + "."
        )
    else:
        reason = (
            "This internship is relevant to your selected domain "
            "and preferences. You can improve your skill match."
        )

    if missing:
        reason += (
            " You can strengthen your profile by learning: "
            + ", ".join(missing)
            + "."
        )

    # Estimate potential score after learning missing skills
    what_if = round(
        min(
            100,
            result["match_percent"]
            + (40 * len(missing) /
               max(1, len(internship["required_skills"])))
        )
    )

    # Learning roadmap
    roadmap = []

    for index in range(0, len(missing), 2):

        week_number = (index // 2) + 1

        week_skills = missing[index:index + 2]

        roadmap.append((
            "Week " + str(week_number),
            "Learn and practise "
            + " and ".join(week_skills)
            + " through small projects."
        ))

    return {
        "match_percent": result["match_percent"],
        "matched": matched,
        "missing": missing,
        "reason": reason,
        "what_if": what_if,
        "roadmap": roadmap,
        "learning_plan": build_learning_plan(missing),
        "eligible": result["eligible"]
    }


# -------------------------------------------------
# ADMIN SKILL GAP TRENDS
# -------------------------------------------------

def skill_gap_trends(students, internships):

    counts = {}

    for user, profile in students:

        recommendations, hidden = recommend(
            user,
            profile,
            internships,
            top_n=1
        )

        if not recommendations:
            continue

        top = recommendations[0]

        for skill in top["missing_skills"]:

            counts[skill] = (
                counts.get(skill, 0) + 1
            )

    trends = sorted(
        counts.items(),
        key=lambda item: item[1],
        reverse=True
    )

    return trends[:10]