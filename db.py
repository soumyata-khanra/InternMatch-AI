import sqlite3
import json
import csv
import io
from pathlib import Path

DB_PATH = Path(__file__).with_name("internmatch.db")


def connect():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    c = connect()

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'student',
            year INTEGER DEFAULT 3,
            branch TEXT DEFAULT 'CSE'
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS profiles (
            user_id INTEGER PRIMARY KEY,
            skills TEXT DEFAULT '[]',
            domain TEXT DEFAULT '',
            mode TEXT DEFAULT '',
            duration_months INTEGER DEFAULT 0,
            location TEXT DEFAULT '',
            min_stipend INTEGER DEFAULT 0,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS internships (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            domain TEXT DEFAULT '',
            mode TEXT DEFAULT 'Remote',
            location TEXT DEFAULT 'Remote',
            duration_months INTEGER DEFAULT 2,
            stipend INTEGER DEFAULT 0,
            min_year INTEGER DEFAULT 2,
            branches TEXT DEFAULT 'ALL',
            required_skills TEXT DEFAULT '',
            description TEXT DEFAULT '',
            deadline TEXT DEFAULT '2026-12-31',
            seats_left INTEGER DEFAULT 5
        )
    """)
    existing_cols = {
        row[1] for row in c.execute("PRAGMA table_info(internships)").fetchall()
    }
    if "deadline" not in existing_cols:
        c.execute("ALTER TABLE internships ADD COLUMN deadline TEXT DEFAULT '2026-12-31'")
    if "seats_left" not in existing_cols:
        c.execute("ALTER TABLE internships ADD COLUMN seats_left INTEGER DEFAULT 5")
    c.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            internship_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            UNIQUE(user_id, internship_id),
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(internship_id) REFERENCES internships(id)
        )
    """)

    # Sample internships for the demonstration
    count = c.execute(
        "SELECT COUNT(*) FROM internships"
    ).fetchone()[0]

    if count == 0:
        sample_jobs = [
            (
                "Data Science Intern",
                "TechNova",
                "Data Science",
                "Remote",
                "Kolkata",
                2,
                12000,
                2,
                "CSE;IT",
                "Python;SQL;Pandas;Machine Learning",
                "Work on data analysis, predictive modelling and business insights."
            ),
            (
                "Machine Learning Intern",
                "AI Solutions",
                "Machine Learning",
                "Hybrid",
                "Kolkata",
                3,
                15000,
                3,
                "CSE;IT",
                "Python;Machine Learning;TensorFlow;NumPy",
                "Develop machine learning models and evaluate their performance."
            ),
            (
                "Python Developer Intern",
                "CodeCraft",
                "Software Development",
                "Remote",
                "India",
                2,
                10000,
                2,
                "ALL",
                "Python;SQL;Git;Flask",
                "Assist in developing Python applications and backend systems."
            ),
            (
                "Web Development Intern",
                "WebWorks",
                "Web Development",
                "On-site",
                "Kolkata",
                3,
                8000,
                2,
                "CSE;IT",
                "HTML;CSS;JavaScript;React",
                "Build responsive websites and interactive web applications."
            ),
            (
                "Business Data Analyst Intern",
                "Insight Analytics",
                "Data Science",
                "Hybrid",
                "India",
                2,
                10000,
                2,
                "ALL",
                "Python;SQL;Excel;Power BI;Statistics",
                "Analyse datasets and prepare reports and dashboards."
            ),
            (
                "Cloud Engineering Intern",
                "CloudTech",
                "Cloud and DevOps",
                "Remote",
                "India",
                3,
                14000,
                3,
                "CSE;IT",
                "AWS;Linux;Docker;Git;Python",
                "Support cloud infrastructure and deployment workflows."
            ),
            (
                "Cybersecurity Intern",
                "SecureNet",
                "Cybersecurity",
                "On-site",
                "Kolkata",
                2,
                9000,
                2,
                "CSE;IT;ECE",
                "Networking;Linux;Python;Cybersecurity",
                "Assist with security monitoring and vulnerability analysis."
            ),
            (
                "UI UX Design Intern",
                "DesignHub",
                "UI/UX Design",
                "Remote",
                "India",
                2,
                10000,
                2,
                "ALL",
                "Figma;UI Design;UX Design;Prototyping",
                "Create user-friendly interfaces and interactive prototypes."
            ),
            (
                "Software Engineering Intern",
                "Innovate Labs",
                "Software Development",
                "Hybrid",
                "Kolkata",
                3,
                16000,
                3,
                "CSE;IT",
                "Java;Python;DSA;Git;SQL",
                "Contribute to software development and testing projects."
            ),
            (
                "Mobile App Development Intern",
                "AppWorks",
                "Mobile Development",
                "Remote",
                "India",
                3,
                12000,
                2,
                "ALL",
                "Java;Kotlin;Android;Git",
                "Develop and test mobile application features."
            )
        ]

        c.executemany("""
            INSERT INTO internships
            (title, company, domain, mode, location,
             duration_months, stipend, min_year, branches,
             required_skills, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, sample_jobs)
    updates = [
        ("2026-12-28", 6, "Data Science Intern"),
        ("2026-12-30", 4, "Machine Learning Intern"),
        ("2026-12-25", 8, "Python Developer Intern"),
        ("2026-12-27", 5, "Web Development Intern"),
        ("2026-12-29", 7, "Business Data Analyst Intern"),
        ("2027-01-05", 3, "Cloud Engineering Intern"),
        ("2026-12-26", 4, "Cybersecurity Intern"),
        ("2027-01-03", 6, "UI UX Design Intern"),
        ("2026-12-31", 5, "Software Engineering Intern"),
        ("2027-01-07", 9, "Mobile App Development Intern"),
    ]

    c.executemany(
        "UPDATE internships SET deadline = ?, seats_left = ? WHERE title = ?",
        updates,
    )
    c.commit()
    c.close()


def get_profile(c, user_id):
    row = c.execute(
        "SELECT * FROM profiles WHERE user_id = ?",
        (user_id,)
    ).fetchone()

    if row is None:
        c.execute(
            "INSERT INTO profiles (user_id) VALUES (?)",
            (user_id,)
        )
        c.commit()

        row = c.execute(
            "SELECT * FROM profiles WHERE user_id = ?",
            (user_id,)
        ).fetchone()

    result = dict(row)

    try:
        result["skills"] = json.loads(result["skills"] or "[]")
    except (ValueError, TypeError):
        result["skills"] = []

    return result


def internships(c):
    rows = c.execute(
        "SELECT * FROM internships ORDER BY id"
    ).fetchall()

    results = []

    for row in rows:
        item = dict(row)

        item["required_skills"] = [
            x.strip()
            for x in (item["required_skills"] or "").split(";")
            if x.strip()
        ]

        item["branches"] = [
            x.strip().upper()
            for x in (item["branches"] or "ALL").replace(",", ";").split(";")
            if x.strip()
        ]

        results.append(item)

    return results


def feedback_map(c, user_id):
    rows = c.execute(
        "SELECT internship_id, action FROM feedback WHERE user_id = ?",
        (user_id,)
    ).fetchall()

    return {
        row["internship_id"]: row["action"]
        for row in rows
    }


def load_csv(c, content):
    reader = csv.DictReader(io.StringIO(content))

    if not reader.fieldnames:
        raise ValueError("CSV file is empty.")

    required = {"title", "company", "required_skills"}

    if not required.issubset(set(reader.fieldnames)):
        raise ValueError(
            "CSV must contain title, company and required_skills columns."
        )

    added = 0
    skipped = 0

    for row in reader:
        try:
            title = (row.get("title") or "").strip()
            company = (row.get("company") or "").strip()
            skills = (row.get("required_skills") or "").strip()

            if not title or not company or not skills:
                skipped += 1
                continue

            c.execute("""
                INSERT INTO internships
                (title, company, domain, mode, location,
                 duration_months, stipend, min_year, branches,
                 required_skills, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                title,
                company,
                row.get("domain", "General"),
                row.get("mode", "Remote"),
                row.get("location", "Remote"),
                int(row.get("duration_months") or 2),
                int(row.get("stipend") or 0),
                int(row.get("min_year") or 2),
                (row.get("branches") or "ALL").replace(",", ";"),
                skills.replace(",", ";"),
                row.get("description", "")
            ))

            added += 1

        except (ValueError, TypeError):
            skipped += 1

    return added, skipped