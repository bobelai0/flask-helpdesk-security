import os
import secrets
import sqlite3
from datetime import timedelta
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, g
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash

from database import get_db, close_db, init_db

load_dotenv()

app = Flask(__name__)

secret_key = os.environ.get("SECRET_KEY", "")
if len(secret_key) < 32:
    raise RuntimeError("SECRET_KEY is missing or too short, it needs at least 32 characters (see .env.example)")

app.config["SECRET_KEY"] = secret_key
app.config["DATABASE"] = os.environ.get("DATABASE", os.path.join(app.root_path, "helpdesk.db"))
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024

# session cookie settings
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE") == "1"
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=30)
app.config["SESSION_REFRESH_EACH_REQUEST"] = False

# this checks the csrf token on every POST
csrf = CSRFProtect(app)

app.teardown_appcontext(close_db)

PRIORITIES = ["Low", "Medium", "High"]
STATUSES = ["Open", "In Progress", "Closed"]


# run with: flask init-db
@app.cli.command("init-db")
def init_db_command():
    if os.path.exists(app.config["DATABASE"]):
        raise FileExistsError("Database already exists, not overwriting it")
    password = secrets.token_urlsafe(18)
    init_db(password)
    print("Password for alice, bob and admin:", password)


@app.before_request
def load_user():
    g.user = None
    user_id = session.get("user_id")
    if user_id is None:
        return
    # session_version goes up on logout, so an old cookie won't match anymore
    db = get_db()
    g.user = db.execute(
        "SELECT id, username, role FROM users WHERE id = ? AND session_version = ?",
        (user_id, session.get("version")),
    ).fetchone()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        if g.user["role"] != "admin":
            abort(403)
        return f(*args, **kwargs)
    return decorated


def get_ticket(ticket_id):
    db = get_db()
    ticket = db.execute(
        "SELECT tickets.*, users.username AS owner FROM tickets "
        "JOIN users ON users.id = tickets.owner_id WHERE tickets.id = ?",
        (ticket_id,),
    ).fetchone()
    if ticket is None:
        abort(404)
    # only the owner or an admin can open a ticket (this was missing before, see F1)
    if ticket["owner_id"] != g.user["id"] and g.user["role"] != "admin":
        abort(403)
    return ticket


def check_ticket(title, description, priority):
    # returns an error message, or None if the form is ok
    if title == "" or len(title) > 100:
        return "Title must be 1 to 100 characters."
    if description == "" or len(description) > 2000:
        return "Description must be 1 to 2000 characters."
    if priority not in PRIORITIES:
        return "Choose a valid priority."
    return None


@app.route("/")
def index():
    return redirect(url_for("dashboard"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")

        if len(username) < 3 or len(username) > 30 or not username.isalnum():
            flash("Username must be 3 to 30 letters or numbers.")
            return render_template("register.html")
        if len(password) < 10 or len(password) > 128:
            flash("Password must be 10 to 128 characters.")
            return render_template("register.html")

        db = get_db()
        try:
            # role isn't taken from the form, new accounts are always "user"
            db.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, generate_password_hash(password)),
            )
            db.commit()
        except sqlite3.IntegrityError:
            flash("That username is taken.")
            return render_template("register.html")

        flash("Account created. Please log in.")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid username or password.")
            return render_template("login.html")

        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        session["version"] = user["session_version"]
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    # clearing the session only affects this browser, so also bump the version
    # in the database. this logs the user out everywhere
    db = get_db()
    db.execute("UPDATE users SET session_version = session_version + 1 WHERE id = ?", (g.user["id"],))
    db.commit()
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    tickets = db.execute(
        "SELECT * FROM tickets WHERE owner_id = ? ORDER BY id DESC", (g.user["id"],)
    ).fetchall()
    return render_template("dashboard.html", tickets=tickets)


@app.route("/search")
@login_required
def search():
    q = request.args.get("q", "").strip()
    if len(q) > 100:
        abort(400)
    # using instr instead of LIKE so % and _ are treated as normal characters
    db = get_db()
    tickets = db.execute(
        "SELECT id, title, priority, status FROM tickets "
        "WHERE owner_id = ? AND instr(lower(title), lower(?)) > 0",
        (g.user["id"], q),
    ).fetchall()
    return render_template("search.html", tickets=tickets, query=q)


@app.route("/tickets/new", methods=["GET", "POST"])
@login_required
def new_ticket():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        priority = request.form.get("priority", "Medium")

        error = check_ticket(title, description, priority)
        if error:
            flash(error)
        else:
            db = get_db()
            cur = db.execute(
                "INSERT INTO tickets (owner_id, title, description, priority) VALUES (?, ?, ?, ?)",
                (g.user["id"], title, description, priority),
            )
            db.commit()
            return redirect(url_for("view_ticket", ticket_id=cur.lastrowid))

    return render_template("ticket_form.html", ticket=None, priorities=PRIORITIES)


@app.route("/tickets/<int:ticket_id>")
@login_required
def view_ticket(ticket_id):
    ticket = get_ticket(ticket_id)
    return render_template("ticket.html", ticket=ticket)


@app.route("/tickets/<int:ticket_id>/edit", methods=["GET", "POST"])
@login_required
def edit_ticket(ticket_id):
    ticket = get_ticket(ticket_id)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        priority = request.form.get("priority", "Medium")
        error = check_ticket(title, description, priority)

        # only admins can change the status, for everyone else it stays the same
        status = ticket["status"]
        if g.user["role"] == "admin":
            status = request.form.get("status", ticket["status"])
            if status not in STATUSES:
                error = "Choose a valid status."

        if error:
            flash(error)
        else:
            db = get_db()
            db.execute(
                "UPDATE tickets SET title = ?, description = ?, priority = ?, status = ? WHERE id = ?",
                (title, description, priority, status, ticket_id),
            )
            db.commit()
            return redirect(url_for("view_ticket", ticket_id=ticket_id))

    return render_template("ticket_form.html", ticket=ticket, priorities=PRIORITIES, statuses=STATUSES)


@app.route("/admin")
@admin_required
def admin():
    db = get_db()
    tickets = db.execute(
        "SELECT tickets.*, users.username AS owner FROM tickets "
        "JOIN users ON users.id = tickets.owner_id ORDER BY tickets.id DESC"
    ).fetchall()
    users = db.execute("SELECT id, username, role FROM users ORDER BY id").fetchall()
    return render_template("admin.html", tickets=tickets, users=users)


@app.route("/admin/users/<int:user_id>/role", methods=["POST"])
@admin_required
def change_role(user_id):
    role = request.form.get("role")
    if role != "user" and role != "admin":
        abort(400)
    # admins can't change their own role
    if user_id == g.user["id"]:
        abort(400)
    db = get_db()
    # also logs that user out so the new role starts with a new login
    db.execute(
        "UPDATE users SET role = ?, session_version = session_version + 1 WHERE id = ?",
        (role, user_id),
    )
    db.commit()
    return redirect(url_for("admin"))


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(500)
def error_page(e):
    return render_template("error.html", error=e), e.code


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
