import os
import json

from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session
from flask_session import Session
from helper import DAY_TO_INDEX, c_greedy, c_easy


# Configure application
app = Flask(__name__)

# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
app.secret_key = "test123"
Session(app)

# Configure CS50 Library to use SQLite database
db = SQL("sqlite:///users.db")
cd = SQL("sqlite:///classes.db")

def group_classes_by_name(rows):
    grouped = {}
    for row in rows:
        name = row["name"]
        if name not in grouped:
            grouped[name] = {
                "name": name,
                "credits": row["credit"],  # classes.db column is "credit", singular
                "meeting_slots": [],
                "rows": [],
            }
        day_idx = DAY_TO_INDEX.get(row["day"])
        period_idx = row["period"] - 1
        if day_idx is None or not (0 <= period_idx <= 5):
            continue
        grouped[name]["meeting_slots"].append((day_idx, period_idx))
        grouped[name]["rows"].append(row)
    return list(grouped.values())

def query_append(name=None, teacher=None, day=None, period=None, year=None, semester=None, credits=None):
    query = "SELECT * FROM classes"
    conditions = []
    parameters = []
    if name:
        conditions.append("name LIKE ?")
        parameters.append(f"%{name}%")
    if teacher:
        conditions.append("teacher LIKE ?")
        parameters.append(f"%{teacher}%")
    if day:
        conditions.append("day = ?")
        parameters.append(day)
    if period:
        conditions.append("period = ?")
        parameters.append(period)
    if year:
        conditions.append("year = ?")
        parameters.append(year)
    if semester:
        conditions.append("semester = ?")
        parameters.append(semester)
    if credits:
        conditions.append("credits = ?")
        parameters.append(credits)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    return cd.execute(query, *parameters)

@app.route("/")
def mainpage():
    courses = db.execute("SELECT name, day, period, teacher, credits, difficulty FROM users")

    seen_names = set()
    total_credits = 0
    total_difficulty = 0
    n = 0
    for c in courses:
        if c["name"] not in seen_names:
            seen_names.add(c["name"])
            total_credits += c["credits"]
            total_difficulty += c["difficulty"]
            n += 1
    if n != 0:
        ave_difficulty = total_difficulty/n
    else:
        ave_difficulty = 0
    recent_names = session.get("recent_additions", [])

    return render_template(
        "mainpage.html", courses=courses, total_credits=total_credits, ave_difficulty=ave_difficulty, recent_names=recent_names
    )

@app.route("/search", methods=["GET", "POST"])
def search():
    classes = []
    if request.method == "POST":
        name = ""
        teacher = ""
        day = None
        period = None
        year = None
        semester = None
        credits = None
        if request.form.get("semester"):
            semester = request.form.get("semester")
        if request.form.get("day"):
            day = request.form.get("day")
        if request.form.get("teacher"):
            teacher = request.form.get("teacher")
        if request.form.get("period"):
            period = request.form.get("period")
        if request.form.get("year"):
            year = request.form.get("year")
        if request.form.get("course"):
            name = request.form.get("course")
        classes = query_append(name, teacher, day, period, year, semester, credits)
        if not classes:
            flash("No results found")
    return render_template("/search.html", classes=classes)

@app.route("/add", methods=["POST"])
def add():
    course = []
    name = request.form.get("name")
    if not name:
        flash("No course selected")
        return redirect("/search")

    course = cd.execute("SELECT * FROM classes WHERE name = ?", name)
    if not course:
        flash("Course not found")
        return redirect("/search")

    for c in course:
        conflict = db.execute(
            "SELECT * FROM users WHERE day = ? AND period = ?",
            c["day"], c["period"]
        )
        if conflict:
            flash(f"Registration failed. Conflict on {c['day']} period {c['period']}")
            return redirect("/search")

    for c in course:
        db.execute(
            "INSERT INTO users (name, day, period, teacher, year, semester, credits, classroom, difficulty) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            c["name"], c["day"], c["period"],
            c["teacher"], c["year"], c["semester"], c["credit"], c["classroom"], c["difficulty"]
        )
    session["recent_additions"] = [name]
    flash("Class registered")
    return redirect("/")

@app.route("/delete", methods=["POST"])
def delete():
    name = request.form.get("name")
    if not name:
        flash("No course selected")
        return redirect("/")

    rows = db.execute("SELECT * FROM users WHERE name = ?", name)
    if not rows:
        flash("Course not found in your schedule")
        return redirect("/")

    db.execute("DELETE FROM users WHERE name = ?", name)
    flash(f"Dropped {name}")
    return redirect("/")

@app.route("/clear", methods=["POST"])
def clear():
    deleted = db.execute("DELETE FROM users")
    if deleted:
        flash("Schedule cleared")
    return redirect("/")


@app.route("/lookup", methods=["POST"])
def lookup():
    name = request.form.get("name")
    if not name:
        flash("No course selected")
        return redirect("/")

    meetings = db.execute("SELECT * FROM users WHERE name = ?", name)
    if not meetings:
        flash("Course not found")
        return redirect("/")

    # Shared fields (teacher/credit/etc.) come from the first row;
    # classroom can differ per slot, so meetings stays a separate list.
    return render_template("lookup.html", course=meetings[0], meetings=meetings)


@app.route("/greedy", methods=["POST"])
def greedy():
    year = request.form.get("year")
    semester = request.form.get("semester")
    if not year or not semester:
        flash("Please select your year and semester before generating a schedule")
        return redirect("/search")

    exclude_day_names = request.form.getlist("exclude_day")
    exclude_period_nums = request.form.getlist("exclude_period")
    exclude_days = [DAY_TO_INDEX[d] for d in exclude_day_names if d in DAY_TO_INDEX]
    exclude_periods = [int(p) - 1 for p in exclude_period_nums if p.isdigit() and 1 <= int(p) <= 6]

    class_rows = cd.execute(
        "SELECT * FROM classes WHERE year = ? AND semester = ?", year, semester
    )
    if not class_rows:
        flash("No classes found for that year and semester")
        return redirect("/search")

    grouped_courses = group_classes_by_name(class_rows)

    # Existing registrations are fixed anchors the algorithm must work around.
    existing_rows = db.execute("SELECT * FROM users")
    occupied_slots = []
    for row in existing_rows:
        day_idx = DAY_TO_INDEX.get(row["day"])
        period_idx = row["period"] - 1
        if day_idx is not None and 0 <= period_idx <= 5:
            occupied_slots.append((day_idx, period_idx))

    # Manually blocked slots from the availability grid (e.g. "no Wed P2/P3" for a
    # part-time job). Functionally identical to an existing registration -- both
    # just mean "don't schedule here" -- so they're merged into the same list.
    blocked_raw = request.form.get("blocked_slots", "[]")
    try:
        blocked_list = json.loads(blocked_raw)
    except (ValueError, TypeError):
        blocked_list = []

    for slot in blocked_list:
        day_name, _, period_str = slot.partition("-")
        day_idx = DAY_TO_INDEX.get(day_name)
        if day_idx is None or not period_str.isdigit():
            continue
        period_idx = int(period_str) - 1
        if 0 <= period_idx <= 5:
            occupied_slots.append((day_idx, period_idx))

    selected_courses = c_greedy(grouped_courses, occupied_slots, exclude_days, exclude_periods)

    if not selected_courses:
        flash("Couldn't fit any additional courses into your open time slots")
        return redirect("/search")

    for course in selected_courses:
        for row in course["rows"]:
            db.execute(
                "INSERT INTO users (name, day, period, teacher, year, semester, credits, classroom, difficulty) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                row["name"], row["day"], row["period"], row["teacher"],
                row["year"], row["semester"], row["credit"], row["classroom"], row["difficulty"]
            )

    session["recent_additions"] = [c["name"] for c in selected_courses]
    flash(f"Added {len(selected_courses)} course(s) to your schedule")
    return redirect("/")

@app.route("/easy", methods=["POST"])
def easy():
    year = request.form.get("year")
    semester = request.form.get("semester")
    if not year or not semester:
        flash("Please select your year and semester before generating a schedule")
        return redirect("/search")

    exclude_day_names = request.form.getlist("exclude_day")
    exclude_period_nums = request.form.getlist("exclude_period")
    exclude_days = [DAY_TO_INDEX[d] for d in exclude_day_names if d in DAY_TO_INDEX]
    exclude_periods = [int(p) - 1 for p in exclude_period_nums if p.isdigit() and 1 <= int(p) <= 6]

    class_rows = cd.execute(
        "SELECT * FROM classes WHERE year = ? AND semester = ?", year, semester
    )
    if not class_rows:
        flash("No classes found for that year and semester")
        return redirect("/search")

    grouped_courses = group_classes_by_name(class_rows)

    existing_rows = db.execute("SELECT * FROM users")
    occupied_slots = []
    for row in existing_rows:
        day_idx = DAY_TO_INDEX.get(row["day"])
        period_idx = row["period"] - 1
        if day_idx is not None and 0 <= period_idx <= 5:
            occupied_slots.append((day_idx, period_idx))

    blocked_raw = request.form.get("blocked_slots", "[]")
    try:
        blocked_list = json.loads(blocked_raw)
    except (ValueError, TypeError):
        blocked_list = []

    for slot in blocked_list:
        day_name, _, period_str = slot.partition("-")
        day_idx = DAY_TO_INDEX.get(day_name)
        if day_idx is None or not period_str.isdigit():
            continue
        period_idx = int(period_str) - 1
        if 0 <= period_idx <= 5:
            occupied_slots.append((day_idx, period_idx))

    selected_courses = c_easy(grouped_courses, occupied_slots, exclude_days, exclude_periods)

    if not selected_courses:
        flash("Couldn't fit any additional courses into your open time slots")
        return redirect("/search")

    for course in selected_courses:
        for row in course["rows"]:
            db.execute(
                "INSERT INTO users (name, day, period, teacher, year, semester, credits, classroom, difficulty) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                row["name"], row["day"], row["period"], row["teacher"],
                row["year"], row["semester"], row["credit"], row["classroom"], row["difficulty"]
            )

    session["recent_additions"] = [c["name"] for c in selected_courses]
    flash(f"Added {len(selected_courses)} course(s) to your schedule")
    return redirect("/")
