"""InternMatch AI - Flask app. Run: python app.py"""

import csv
import io
import json
from functools import wraps

from flask import (
    Flask, Response, abort, flash, g, redirect,
    render_template, request, session, url_for
)
from werkzeug.security import check_password_hash, generate_password_hash

import db
import engine

app = Flask(__name__)
app.secret_key = "change-this-secret-before-real-use"

DOMAINS = [
    "Data Science", "Machine Learning", "Web Development",
    "Software Development", "Mobile Development", "Cybersecurity",
    "Cloud and DevOps", "UI/UX Design"
]

BRANCHES = ["CSE", "IT", "ECE", "EEE", "ME", "CE"]


def seed_users():
    c = db.connect()

    users = [
        ("Admin", "admin@demo.com", "admin123", "admin", 4),
        ("Shreya Ghosh", "shreya@demo.com", "demo123", "student", 3),
        ("Campus Placement Cell", "placement@demo.com", "place123", "placement", 4),
        ("TechNova HR", "hr@technova.com", "comp123", "company", 4)
    ]

    for name, email, pw, role, year in users:
        if not c.execute(
            "SELECT 1 FROM users WHERE email=?", (email,)
        ).fetchone():

            cur = c.execute(
                """INSERT INTO users
                (name,email,password_hash,role,year,branch)
                VALUES (?,?,?,?,?,'CSE')""",
                (name, email, generate_password_hash(pw), role, year)
            )

            c.execute(
                "INSERT INTO profiles (user_id) VALUES (?)",
                (cur.lastrowid,)
            )

            if role == "student":
                c.execute(
                    """UPDATE profiles
                    SET skills=?, domain='Data Science',
                    mode='Remote', duration_months=2
                    WHERE user_id=?""",
                    (
                        json.dumps([
                            "Python", "SQL", "Pandas",
                            "Machine Learning"
                        ]),
                        cur.lastrowid
                    )
                )

    c.commit()
    c.close()


db.init_db()
seed_users()


# -------------------- HELPERS --------------------

@app.before_request
def load_user():
    g.user = None

    if session.get("uid"):
        c = db.connect()
        row = c.execute(
            "SELECT * FROM users WHERE id=?",
            (session["uid"],)
        ).fetchone()
        c.close()

        g.user = dict(row) if row else None


def page(template, **ctx):
    return render_template(
        template + ".html",
        user=g.user,
        domains=DOMAINS,
        **ctx
    )


def login_required(f):
    @wraps(f)
    def wrapper(*a, **k):
        if not g.user:
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return f(*a, **k)
    return wrapper


def admin_required(f):
    @wraps(f)
    @login_required
    def wrapper(*a, **k):
        if g.user["role"] != "admin":
            abort(403)
        return f(*a, **k)
    return wrapper
def role_required(*roles):
    def decorator(f):
        @wraps(f)
        @login_required
        def wrapper(*a, **k):
            if g.user["role"] not in roles:
                abort(403)
            return f(*a, **k)
        return wrapper
    return decorator

def read_resume(file):
    name = (file.filename or "").lower()
    data = file.read()

    if name.endswith(".pdf"):
        return engine.extract_text_from_pdf(data)

    if name.endswith(".txt"):
        return data.decode("utf-8", "ignore")

    raise ValueError("Please upload a PDF or TXT resume.")


def split_skills(text):
    out = []

    for s in text.split(","):
        s = engine.normalise_skill(s)

        if s and s not in out:
            out.append(s)

    return out


# -------------------- PUBLIC PAGES --------------------

@app.route("/")
def home():
    return page("home")

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        role = request.form.get("role", "student")

        if role not in ("student", "placement", "company", "admin"):
            role = "student"

        if not name or "@" not in email or len(pw) < 6:
            flash(
                "Enter your name, a valid email and a password with 6 or more characters.",
                "danger"
            )

        else:
            c = db.connect()

            if c.execute(
                "SELECT 1 FROM users WHERE email=?", (email,)
            ).fetchone():

                flash(
                    "This email is already registered. Please log in.",
                    "danger"
                )

            else:
                cur = c.execute(
                    """INSERT INTO users
                    (name,email,password_hash,role,year,branch)
                    VALUES (?,?,?,?,3,'CSE')""",
                    (name, email, generate_password_hash(pw), role)
                )

                c.execute(
                    "INSERT INTO profiles (user_id) VALUES (?)",
                    (cur.lastrowid,)
                )

                c.commit()
                session["uid"] = cur.lastrowid
                c.close()

                destinations = {
                    "admin": ("admin", "Admin account created!"),
                    "placement": ("placement", "Placement Cell account created!"),
                    "company": ("company", "Company account created!"),
                    "student": ("profile", "Account created! Upload your resume to get your matches.")
                }

                dest, msg = destinations[role]
                flash(msg, "success")
                return redirect(url_for(dest))

            c.close()

    return page("auth", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        c = db.connect()

        row = c.execute(
            "SELECT * FROM users WHERE email=?",
            (request.form.get("email", "").strip().lower(),)
        ).fetchone()

        c.close()

        if row and check_password_hash(
            row["password_hash"],
            request.form.get("password", "")
        ):
            session["uid"] = row["id"]

            role_redirects = {
                "admin": "admin",
                "placement": "placement",
                "company": "company",
                "student": "dashboard"
            }

            return redirect(
                url_for(role_redirects.get(row["role"], "dashboard"))
            )

        flash("Wrong email or password.", "danger")

    return page("auth", mode="login")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# -------------------- STUDENT PAGES --------------------

def to_int(value, default=0):
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    c = db.connect()
    uid = g.user["id"]
    prof = db.get_profile(c, uid)
    if request.method == "POST":
        f = request.form
        action = f.get("action", "save")
        skills = split_skills(f.get("skills", ""))
        note = None
        file = request.files.get("resume")
        if file and file.filename:
            try:
                text = read_resume(file)
                if not text.strip():
                    note = ("No text found in this resume. Scanned PDFs are not supported.", "danger")
                else:
                    found = engine.extract_skills(text)
                    skills += [s for s in found if s not in skills]
                    note = ("Resume analysed. Skills found: " + (", ".join(found) if found else "none") + ".",
                            "success" if found else "warning")
            except ImportError:
                note = ("PDF reading needs the pypdf package. Run: pip install pypdf", "danger")
            except ValueError as err:
                note = (str(err), "danger")
            except Exception:
                note = ("Could not read this file. Try a text-based PDF or a TXT file.", "danger")
        elif action == "upload":
            note = ("Choose a resume file first.", "warning")
        c.execute("UPDATE users SET name=?, year=?, branch=? WHERE id=?",
                  (f.get("name", "").strip() or g.user["name"], to_int(f.get("year"), 3), f.get("branch", "CSE"), uid))
        c.execute("UPDATE profiles SET skills=?, domain=?, mode=?, duration_months=?, location=?, min_stipend=? WHERE user_id=?",
                  (json.dumps(skills), f.get("domain", ""), f.get("mode", ""), to_int(f.get("duration")),
                   f.get("location", "").strip(), to_int(f.get("min_stipend")), uid))
        c.commit()
        c.close()
        if note:
            flash(*note)
        if action == "upload":
            return redirect(url_for("profile"))
        flash("Profile saved. Your matches are updated.", "success")
        return redirect(url_for("dashboard"))
    c.close()
    return page("profile", prof=prof, branches=BRANCHES)


@app.route("/dashboard")
@login_required
def dashboard():

    if g.user["role"] == "admin":
        return redirect(url_for("admin"))

    c = db.connect()

    prof = db.get_profile(c, g.user["id"])
    its = db.internships(c)
    fb = db.feedback_map(c, g.user["id"])

    c.close()

    filters = {
        k: request.args.get(k, "")
        for k in ("domain", "mode", "max_duration", "min_stipend")
    }

    results, hidden = engine.recommend(
        g.user, prof, its, fb, filters, top_n=12
    )

    top = results[0]["match_percent"] if results else None
    prev = session.get("last_top")

    if not any(filters.values()) and top is not None:
        session["last_top"] = top

    improved = (
        (prev, top)
        if prev is not None and top is not None
        and top > prev and not any(filters.values())
        else None
    )

    saved_count = sum(
        1 for a in fb.values()
        if a in ("saved", "applied")
    )

    return page(
        "dashboard",
        prof=prof,
        results=results,
        hidden=hidden,
        saved=saved_count,
        filters=filters,
        improved=improved
    )


@app.route("/internship/<int:iid>")
@login_required
def detail(iid):

    c = db.connect()

    prof = db.get_profile(c, g.user["id"])
    its = db.internships(c)
    fb = db.feedback_map(c, g.user["id"])

    c.close()

    item = next(
        (i for i in its if i["id"] == iid),
        None
    )

    if not item:
        abort(404)

    return page(
        "detail",
        it=item,
        a=engine.explain(g.user, prof, item, its, fb)
    )


@app.route("/feedback/<int:iid>/<action>", methods=["POST"])
@login_required
def feedback(iid, action):

    if action not in ("saved", "applied", "not_interested"):
        abort(400)

    c = db.connect()

    if c.execute(
        "SELECT 1 FROM internships WHERE id=?", (iid,)
    ).fetchone():

        c.execute(
            """INSERT OR REPLACE INTO feedback
            (user_id, internship_id, action)
            VALUES (?,?,?)""",
            (g.user["id"], iid, action)
        )

        c.commit()

        messages = {
            "saved": "Saved to your list.",
            "applied": "Marked as applied. Good luck!",
            "not_interested": "Got it. We will show fewer like this."
        }

        flash(messages[action], "success")

    c.close()

    nxt = request.form.get("next", "")

    return redirect(
        nxt if nxt.startswith("/")
        else url_for("dashboard")
    )


@app.route("/saved")
@login_required
def saved():

    c = db.connect()

    rows = c.execute(
        """SELECT i.id, i.title, i.company, i.mode,
        i.location, i.duration_months, f.action
        FROM feedback f
        JOIN internships i ON i.id=f.internship_id
        WHERE f.user_id=?
        AND f.action IN ('saved','applied')
        ORDER BY f.id DESC""",
        (g.user["id"],)
    ).fetchall()

    c.close()

    return page(
        "saved",
        items=[dict(r) for r in rows]
    )
@app.route("/placement")
@role_required("placement", "admin")
def placement():
    c = db.connect()
    its = db.internships(c)
    students = [
        (dict(u), db.get_profile(c, u["id"]))
        for u in c.execute("SELECT * FROM users WHERE role='student' ORDER BY id")
    ]
    applied = c.execute("SELECT COUNT(*) FROM feedback WHERE action='applied'").fetchone()[0]
    saved_cnt = c.execute("SELECT COUNT(*) FROM feedback WHERE action='saved'").fetchone()[0]
    c.close()

    rows = []
    for u, p in students:
        top, _ = engine.recommend(u, p, its, top_n=1)
        rows.append({
            "name": u["name"],
            "email": u["email"],
            "branch": u["branch"],
            "year": u["year"],
            "skills": len(p["skills"]),
            "top": top[0]["match_percent"] if top else 0,
            "title": top[0]["title"] if top else "-"
        })

    trends = engine.skill_gap_trends(students, its)
    peak = max([n for _, n in trends] or [1])

    return page(
        "placement",
        total=len(its),
        rows=rows,
        applied=applied,
        saved_cnt=saved_cnt,
        trends=trends,
        peak=peak,
        items=its[::-1]
    )


@app.route("/company")
@role_required("company", "admin")
def company():
    c = db.connect()
    its = db.internships(c)
    students = [
        (dict(u), db.get_profile(c, u["id"]))
        for u in c.execute("SELECT * FROM users WHERE role='student' ORDER BY id")
    ]
    fb_rows = c.execute(
        "SELECT internship_id, action, COUNT(*) as cnt FROM feedback GROUP BY internship_id, action"
    ).fetchall()
    c.close()

    interest = {}
    for r in fb_rows:
        interest.setdefault(r["internship_id"], {"saved": 0, "applied": 0})
        if r["action"] in ("saved", "applied"):
            interest[r["internship_id"]][r["action"]] = r["cnt"]

    job_stats = []
    for it in its:
        eligible_matches = 0
        for u, p in students:
            m = engine.calculate_match(u, p, it)
            if m["eligible"] and m["match_percent"] >= 40:
                eligible_matches += 1
        counts = interest.get(it["id"], {"saved": 0, "applied": 0})
        job_stats.append({
            **it,
            "eligible_matches": eligible_matches,
            "saved_count": counts["saved"],
            "applied_count": counts["applied"]
        })

    return page("company", jobs=job_stats, total_students=len(students))

# -------------------- ADMIN PAGES --------------------

@app.route("/admin")
@admin_required
def admin():

    c = db.connect()

    its = db.internships(c)

    students = [
        (dict(u), db.get_profile(c, u["id"]))
        for u in c.execute(
            "SELECT * FROM users WHERE role='student' ORDER BY id"
        )
    ]

    applied = c.execute(
        "SELECT COUNT(*) FROM feedback WHERE action='applied'"
    ).fetchone()[0]

    c.close()

    rows = []

    for u, p in students:

        top, _ = engine.recommend(
            u, p, its, top_n=1
        )

        rows.append({
            "name": u["name"],
            "email": u["email"],
            "year": u["year"],
            "skills": len(p["skills"]),
            "top": top[0]["match_percent"] if top else 0,
            "title": top[0]["title"] if top else "-"
        })

    trends = engine.skill_gap_trends(students, its)

    peak = max(
        [n for _, n in trends] or [1]
    )

    return page(
        "admin",
        total=len(its),
        rows=rows,
        applied=applied,
        trends=trends,
        peak=peak,
        items=its[-40:][::-1]
    )


@app.route("/admin/add", methods=["POST"])
@role_required("admin","placement","company")
def admin_add():

    f = request.form

    skills = ";".join(
        split_skills(f.get("skills", ""))
    )

    if (
        not f.get("title", "").strip()
        or not f.get("company", "").strip()
        or not skills
    ):
        flash(
            "Job title, company and skills are required.",
            "danger"
        )
        nxt = request.form.get("next", "").strip()
        return redirect(nxt if nxt.startswith("/") else url_for("admin"))
    c = db.connect()

    c.execute(
        """INSERT INTO internships
        (title,company,domain,mode,location,duration_months,
        stipend,min_year,branches,required_skills,description)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (
            f["title"].strip(),
            f["company"].strip(),
            f.get("domain", "General"),
            f.get("mode", "Remote"),
            f.get("location", "Remote").strip() or "Remote",
            int(f.get("duration") or 2),
            int(f.get("stipend") or 0),
            int(f.get("min_year") or 2),
            f.get("branches", "ALL").replace(",", ";").strip() or "ALL",
            skills,
            f.get("description", "").strip()
        )
    )

    c.commit()
    c.close()

    flash("Internship added.", "success")

    nxt = request.form.get("next", "").strip()
    return redirect(nxt if nxt.startswith("/") else url_for("admin"))


@app.route("/admin/upload", methods=["POST"])
@admin_required
def admin_upload():

    f = request.files.get("csv")

    if not f or not f.filename:
        flash("Choose a CSV file first.", "warning")
        return redirect(url_for("admin"))

    c = db.connect()

    try:
        added, skipped = db.load_csv(
            c,
            f.read().decode("utf-8-sig", "ignore")
        )

        c.commit()

        flash(
            "Added %d internships (%d skipped)." % (added, skipped),
            "success"
        )

    except ValueError as err:
        flash(str(err), "danger")

    c.close()

    return redirect(url_for("admin"))


@app.route("/admin/delete/<int:iid>", methods=["POST"])
@admin_required
def admin_delete(iid):

    c = db.connect()

    c.execute(
        "DELETE FROM feedback WHERE internship_id=?",
        (iid,)
    )

    c.execute(
        "DELETE FROM internships WHERE id=?",
        (iid,)
    )

    c.commit()
    c.close()

    flash("Internship deleted.", "success")

    return redirect(url_for("admin"))


@app.route("/admin/report.csv")
@admin_required
def admin_report():

    c = db.connect()
    its = db.internships(c)

    buf = io.StringIO()
    w = csv.writer(buf)

    w.writerow([
        "name", "email", "year", "skills_found",
        "top_match_percent", "top_internship",
        "missing_skills"
    ])

    for u in c.execute(
        "SELECT * FROM users WHERE role='student' ORDER BY id"
    ).fetchall():

        p = db.get_profile(c, u["id"])

        top, _ = engine.recommend(
            dict(u), p, its, top_n=1
        )

        t = top[0] if top else None

        w.writerow([
            u["name"],
            u["email"],
            u["year"],
            len(p["skills"]),
            t["match_percent"] if t else 0,
            t["title"] if t else "",
            ";".join(t["missing_skills"]) if t else ""
        ])

    c.close()

    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition":
            "attachment; filename=readiness_report.csv"
        }
    )


# -------------------- RUN APPLICATION --------------------

if __name__ == "__main__":
    app.run(debug=True)