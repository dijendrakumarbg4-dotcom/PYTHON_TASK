"""
app.py
Main Flask web server for the To-Do List & Reminder web application.
Run with: python app.py
"""

import os
from datetime import date, datetime

from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect

import database

app = Flask(__name__)
secret_key = os.environ.get("FLASK_SECRET_KEY")
if not secret_key:
    raise RuntimeError("Set the FLASK_SECRET_KEY environment variable before starting TaskTrack.")

app.config.update(
    SECRET_KEY=secret_key,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)
CSRFProtect(app)

demo_mode = os.environ.get("TASKTRACK_DEMO_MODE", "true").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}

DEMO_USER_ID = "demo:tasktrack"
database.init_db()


@app.before_request
def require_sign_in():
    if request.endpoint in {"login", "demo_session", "static"} or request.endpoint is None:
        return None
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return None


@app.route("/login")
def login():
    if session.get("user_id"):
        return redirect(url_for("index"))
    return render_template("login.html", demo_mode=demo_mode)


@app.route("/auth/demo", methods=["POST"])
def demo_session():
    if not demo_mode:
        return jsonify(error="Demo mode is disabled."), 404

    session.clear()
    session["user_id"] = DEMO_USER_ID
    session["user_name"] = "Demo guest"
    session["demo_mode"] = True
    return redirect(url_for("index"))


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


def validate_task_input(title, due_date):
    """
    Validate user input on the server before saving to SQLite.
    Returns (clean_title, clean_due_date, error_message).
    """
    clean_title = title.strip()
    clean_due_date = due_date.strip()

    if not clean_title:
        return None, None, "Task title cannot be empty."

    if len(clean_title) > 200:
        return None, None, "Task title must be 200 characters or fewer."

    if clean_due_date:
        try:
            datetime.strptime(clean_due_date, "%Y-%m-%d")
        except ValueError:
            return None, None, "Invalid due date format. Please pick a valid date."
    else:
        clean_due_date = None

    return clean_title, clean_due_date, None


def build_reminders(pending_tasks):
    """Attach a due-date label and CSS badge class to each pending task."""
    today = date.today()
    reminders = []

    for task in pending_tasks:
        item = dict(task)

        if task["due_date"]:
            try:
                due_obj = datetime.strptime(task["due_date"], "%Y-%m-%d").date()
                days_diff = (due_obj - today).days

                if days_diff < 0:
                    days_late = abs(days_diff)
                    day_word = "day" if days_late == 1 else "days"
                    item["status_label"] = f"OVERDUE ({days_late} {day_word} ago)"
                    item["status_class"] = "badge-overdue"
                elif days_diff == 0:
                    item["status_label"] = "DUE TODAY"
                    item["status_class"] = "badge-today"
                else:
                    day_word = "day" if days_diff == 1 else "days"
                    item["status_label"] = f"due in {days_diff} {day_word}"
                    item["status_class"] = "badge-upcoming"
            except ValueError:
                item["status_label"] = "No due date"
                item["status_class"] = "badge-none"
        else:
            item["status_label"] = "No due date"
            item["status_class"] = "badge-none"

        reminders.append(item)

    return reminders


@app.route("/")
def index():
    user_id = session["user_id"]
    all_tasks = database.get_all_tasks(user_id)
    pending_tasks = database.get_pending_tasks(user_id)
    reminders = build_reminders(pending_tasks)

    return render_template(
        "index.html",
        tasks=all_tasks,
        reminders=reminders,
        today_str=date.today().isoformat(),
        today_label=date.today().strftime("%A, %B ") + str(date.today().day),
    )


@app.route("/add", methods=["POST"])
def add():
    title = request.form.get("title", "")
    due_date = request.form.get("due_date", "")

    clean_title, clean_due_date, error = validate_task_input(title, due_date)
    if error:
        flash(error, "error")
        return redirect(url_for("index"))

    database.add_task(clean_title, clean_due_date, session["user_id"])
    flash("Task added successfully!", "success")
    return redirect(url_for("index"))


@app.route("/toggle/<int:task_id>", methods=["POST"])
def toggle(task_id):
    success = database.toggle_task(task_id, session["user_id"])
    if not success:
        flash("Task not found.", "error")
    return redirect(url_for("index"))


@app.route("/edit/<int:task_id>", methods=["GET", "POST"])
def edit(task_id):
    user_id = session["user_id"]
    task = database.get_task_by_id(task_id, user_id)
    if task is None:
        flash("Task not found.", "error")
        return redirect(url_for("index"))

    if request.method == "POST":
        title = request.form.get("title", "")
        due_date = request.form.get("due_date", "")

        clean_title, clean_due_date, error = validate_task_input(title, due_date)
        if error:
            flash(error, "error")
            return render_template("edit.html", task=task)

        database.update_task(task_id, clean_title, clean_due_date, user_id)
        flash("Task updated!", "success")
        return redirect(url_for("index"))

    return render_template("edit.html", task=task)


@app.route("/delete/<int:task_id>", methods=["POST"])
def delete(task_id):
    user_id = session["user_id"]
    task = database.get_task_by_id(task_id, user_id)
    if task is None:
        flash("Task not found.", "error")
    else:
        database.delete_task(task_id, user_id)
        flash("Task deleted.", "info")
    return redirect(url_for("index"))


@app.route("/completed")
def completed():
    completed_tasks = database.get_completed_tasks(session["user_id"])

    grouped_tasks = {}
    for task in completed_tasks:
        comp_date = task["completed_date"] or "Unknown Date"
        if comp_date not in grouped_tasks:
            grouped_tasks[comp_date] = []
        grouped_tasks[comp_date].append(task)

    return render_template(
        "completed.html",
        grouped_tasks=grouped_tasks,
        total_completed=len(completed_tasks),
    )


@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(error):
    return render_template("500.html"), 500


if __name__ == "__main__":
    app.run(debug=False)
