import sqlite3

from flask import current_app, g
from werkzeug.security import generate_password_hash


def get_db():
    # one connection per request
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(password):
    db = get_db()
    db.executescript("""
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            session_version INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_id INTEGER NOT NULL REFERENCES users (id),
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            priority TEXT NOT NULL DEFAULT 'Medium',
            status TEXT NOT NULL DEFAULT 'Open',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # fake accounts for the demo, they all get the same random password
    for username, role in [("alice", "user"), ("bob", "user"), ("admin", "admin")]:
        db.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
            (username, generate_password_hash(password), role),
        )

    # alice is user 1, bob is user 2
    tickets = [
        (1, "Laptop will not connect to Wi-Fi", "Started after the last update. Room 204.", "High"),
        (1, "Request for second monitor", "Would like a second monitor for the front desk.", "Low"),
        (2, "Payroll portal shows wrong address", "It lists my old address, 12 Sample Street.", "Medium"),
        (2, "Printer jam on floor 3", "The printer next to the break room keeps jamming.", "Medium"),
    ]
    for t in tickets:
        db.execute("INSERT INTO tickets (owner_id, title, description, priority) VALUES (?, ?, ?, ?)", t)
    db.commit()
