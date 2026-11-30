"""
db.py - SQLite database helpers for the LAN-Based Group Task Monitoring System.

Version 3 adds: task deletion, member-filtered task lists, who-wrote-what in the
update log, and a persistent chat (messages table).

Every function opens its own short-lived connection while holding a lock,
so many server threads can safely use the database.
"""

import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks.db")

VALID_PRIORITIES = ("Low", "Medium", "High")
VALID_STATUSES = ("Pending", "In Progress", "Completed")
VALID_ROLES = ("leader", "member")

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"   # example: 2026-11-25 08:30:00
DATE_FORMAT = "%Y-%m-%d"            # example: 2026-12-01

DUPLICATE_WINDOW_SECONDS = 10

MAX_NAME_LENGTH = 50
MAX_NOTE_LENGTH = 300
MAX_CHAT_LENGTH = 500
HISTORY_LIMIT = 10                  # update-log entries sent per task
CHAT_PAGE_LIMIT = 200               # most messages sent at once

MAX_LENGTHS = {
    "Group name": 100,
    "Task title": 150,
    "Description": 1000,
    "Assigned member": MAX_NAME_LENGTH,
}

db_lock = threading.Lock()


class DuplicateTaskError(Exception):
    """Raised when the same task was just submitted a moment ago."""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def now_string():
    """Return the current date and time as text, e.g. '2026-11-25 08:30:00'."""
    return datetime.now().strftime(TIME_FORMAT)


@contextmanager
def db_session():
    """
    Open the database safely: take the lock, open a connection, save (commit)
    if everything worked or undo (rollback) if it failed, then always close.
    Use it like:  with db_session() as conn: ...
    """
    with db_lock:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def _clean(value):
    """Turn any value into text with extra spaces removed from both ends."""
    if value is None:
        return ""
    return str(value).strip()


def _validate_deadline(deadline):
    """Make sure the deadline looks like YYYY-MM-DD and is a real date."""
    try:
        datetime.strptime(deadline, DATE_FORMAT)
    except ValueError:
        raise ValueError("Deadline must be a valid date in YYYY-MM-DD format.")


def _validate_task_fields(group_name, title, description, assigned_to,
                          priority, deadline):
    """
    Clean and check the six editable task fields (used by create AND edit).
    Returns the cleaned values or raises ValueError with a friendly message.
    """
    group_name = _clean(group_name)
    title = _clean(title)
    description = _clean(description)                 # may be empty
    assigned_to = " ".join(_clean(assigned_to).split())
    priority = _clean(priority)
    deadline = _clean(deadline)

    if not group_name:
        raise ValueError("Group name is required.")
    if not title:
        raise ValueError("Task title is required.")
    if not assigned_to:
        raise ValueError("Assigned member is required.")
    if not deadline:
        raise ValueError("Deadline is required.")
    if priority not in VALID_PRIORITIES:
        raise ValueError("Priority must be Low, Medium, or High.")
    _validate_deadline(deadline)

    checks = (("Group name", group_name), ("Task title", title),
              ("Description", description), ("Assigned member", assigned_to))
    for label, value in checks:
        if len(value) > MAX_LENGTHS[label]:
            raise ValueError(
                f"{label} is too long (maximum {MAX_LENGTHS[label]} characters)."
            )
    return group_name, title, description, assigned_to, priority, deadline


def _log_update(conn, task_id, status, note, stamp, updated_by=""):
    """Add one line to the task's update history."""
    conn.execute(
        "INSERT INTO task_updates (task_id, status, note, updated_by, updated_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (task_id, status, note, updated_by, stamp),
    )


def _attach_updates(conn, tasks):
    """Give each task dictionary an 'updates' list (newest first, limited)."""
    by_task = {}
    ids = [task["task_id"] for task in tasks]
    if ids:
        marks = ",".join("?" * len(ids))   # builds "?,?,?" - values stay safe
        rows = conn.execute(
            "SELECT task_id, status, note, updated_by, updated_at "
            "FROM task_updates WHERE task_id IN (" + marks + ") "
            "ORDER BY update_id DESC",
            ids,
        ).fetchall()
        for row in rows:
            entries = by_task.setdefault(row["task_id"], [])
            if len(entries) < HISTORY_LIMIT:
                entries.append(dict(row))
    for task in tasks:
        task["updates"] = by_task.get(task["task_id"], [])


# ---------------------------------------------------------------------------
# Setup (also upgrades an older tasks.db automatically)
# ---------------------------------------------------------------------------

def init_db():
    """Create the tables if needed and upgrade older databases. Safe to repeat."""
    with db_session() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                task_id       INTEGER PRIMARY KEY AUTOINCREMENT,
                group_name    TEXT NOT NULL,
                title         TEXT NOT NULL,
                description   TEXT NOT NULL DEFAULT '',
                assigned_to   TEXT NOT NULL,
                priority      TEXT NOT NULL
                              CHECK (priority IN ('Low', 'Medium', 'High')),
                deadline      TEXT NOT NULL,
                status        TEXT NOT NULL DEFAULT 'Pending'
                              CHECK (status IN ('Pending', 'In Progress', 'Completed')),
                updated_at    TEXT NOT NULL,
                progress_note TEXT NOT NULL DEFAULT ''
            )
            """
        )
        columns = [r["name"] for r in conn.execute("PRAGMA table_info(tasks)")]
        if "progress_note" not in columns:
            conn.execute(
                "ALTER TABLE tasks ADD COLUMN progress_note TEXT NOT NULL DEFAULT ''"
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS task_updates (
                update_id  INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id    INTEGER NOT NULL,
                status     TEXT NOT NULL,
                note       TEXT NOT NULL DEFAULT '',
                updated_by TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            )
            """
        )
        columns = [r["name"] for r in conn.execute("PRAGMA table_info(task_updates)")]
        if "updated_by" not in columns:
            conn.execute(
                "ALTER TABLE task_updates ADD COLUMN updated_by TEXT NOT NULL DEFAULT ''"
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                message_id  INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_name TEXT NOT NULL,
                sender_role TEXT NOT NULL
                            CHECK (sender_role IN ('leader', 'member')),
                text        TEXT NOT NULL,
                sent_at     TEXT NOT NULL
            )
            """
        )


# ---------------------------------------------------------------------------
# Task functions
# ---------------------------------------------------------------------------

def create_task(group_name, title, description, assigned_to,
                priority, deadline, status="Pending", created_by=""):
    """
    CREATE: validate, then save a new task. Returns the saved task (dict).
    Raises ValueError for bad input, DuplicateTaskError for double-submits.
    """
    (group_name, title, description, assigned_to,
     priority, deadline) = _validate_task_fields(
        group_name, title, description, assigned_to, priority, deadline)

    status = _clean(status) or "Pending"
    if status not in VALID_STATUSES:
        raise ValueError("Status must be Pending, In Progress, or Completed.")

    with db_session() as conn:
        row = conn.execute(
            """
            SELECT updated_at FROM tasks
            WHERE lower(group_name) = lower(?)
              AND lower(title) = lower(?)
              AND lower(assigned_to) = lower(?)
              AND deadline = ?
            ORDER BY task_id DESC LIMIT 1
            """,
            (group_name, title, assigned_to, deadline),
        ).fetchone()

        if row is not None:
            saved_at = datetime.strptime(row["updated_at"], TIME_FORMAT)
            age_seconds = (datetime.now() - saved_at).total_seconds()
            if age_seconds < DUPLICATE_WINDOW_SECONDS:
                raise DuplicateTaskError(
                    "This task was just submitted. Please wait a moment "
                    "before submitting it again."
                )

        stamp = now_string()
        cursor = conn.execute(
            """
            INSERT INTO tasks (group_name, title, description, assigned_to,
                               priority, deadline, status, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (group_name, title, description, assigned_to,
             priority, deadline, status, stamp),
        )
        new_id = cursor.lastrowid
        _log_update(conn, new_id, status, "Task created.", stamp, _clean(created_by))
        saved = conn.execute(
            "SELECT * FROM tasks WHERE task_id = ?", (new_id,)
        ).fetchone()
        return dict(saved)


def edit_task(task_id, group_name, title, description, assigned_to,
              priority, deadline, edited_by=""):
    """
    EDIT: change a task's details (not its status). Same checks as create_task.
    Returns the updated task, or None if the task_id does not exist.
    """
    (group_name, title, description, assigned_to,
     priority, deadline) = _validate_task_fields(
        group_name, title, description, assigned_to, priority, deadline)

    with db_session() as conn:
        row = conn.execute(
            "SELECT status FROM tasks WHERE task_id = ?", (task_id,)
        ).fetchone()
        if row is None:
            return None

        stamp = now_string()
        conn.execute(
            """
            UPDATE tasks
            SET group_name = ?, title = ?, description = ?, assigned_to = ?,
                priority = ?, deadline = ?, updated_at = ?
            WHERE task_id = ?
            """,
            (group_name, title, description, assigned_to,
             priority, deadline, stamp, task_id),
        )
        _log_update(conn, task_id, row["status"], "Task details edited.",
                    stamp, _clean(edited_by))
        saved = conn.execute(
            "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
        ).fetchone()
        return dict(saved)


def get_all_tasks(assigned_to=None):
    """
    READ: return tasks (newest update first), each with an 'updates' list.
    If assigned_to is given, only that member's tasks are returned
    (name match ignores UPPER/lower case).
    """
    with db_session() as conn:
        if assigned_to is None:
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY updated_at DESC, task_id DESC"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE lower(assigned_to) = lower(?) "
                "ORDER BY updated_at DESC, task_id DESC",
                (" ".join(_clean(assigned_to).split()),),
            ).fetchall()
        tasks = [dict(row) for row in rows]
        _attach_updates(conn, tasks)
        return tasks


def get_task(task_id):
    """READ: return one task (with its 'updates' list), or None if missing."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
        ).fetchone()
        if row is None:
            return None
        task = dict(row)
        _attach_updates(conn, [task])
        return task


def update_task_status(task_id, new_status, note="", updated_by=""):
    """
    UPDATE: change a task's status and/or post a progress note.
    Returns the updated task, or None if the task_id does not exist.
    Raises ValueError for a bad status, a too-long note, or nothing to update.
    """
    new_status = _clean(new_status)
    note = _clean(note)
    updated_by = _clean(updated_by)

    if new_status not in VALID_STATUSES:
        raise ValueError("Status must be Pending, In Progress, or Completed.")
    if len(note) > MAX_NOTE_LENGTH:
        raise ValueError(
            f"Progress note is too long (maximum {MAX_NOTE_LENGTH} characters)."
        )

    with db_session() as conn:
        row = conn.execute(
            "SELECT status, progress_note FROM tasks WHERE task_id = ?",
            (task_id,),
        ).fetchone()
        if row is None:
            return None

        if new_status == row["status"] and not note:
            raise ValueError(
                "Nothing to update: choose a different status or write a "
                "progress note."
            )

        stamp = now_string()
        latest_note = note if note else row["progress_note"]
        conn.execute(
            "UPDATE tasks SET status = ?, progress_note = ?, updated_at = ? "
            "WHERE task_id = ?",
            (new_status, latest_note, stamp, task_id),
        )
        _log_update(conn, task_id, new_status, note, stamp, updated_by)
        saved = conn.execute(
            "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
        ).fetchone()
        return dict(saved)


def delete_task(task_id):
    """DELETE: remove a task and its history. Returns True if deleted."""
    with db_session() as conn:
        conn.execute("DELETE FROM task_updates WHERE task_id = ?", (task_id,))
        cursor = conn.execute("DELETE FROM tasks WHERE task_id = ?", (task_id,))
        return cursor.rowcount > 0


def list_members():
    """Return the sorted list of member names that have tasks assigned."""
    with db_session() as conn:
        rows = conn.execute("SELECT DISTINCT assigned_to FROM tasks").fetchall()
    names = {}
    for row in rows:
        name = row["assigned_to"].strip()
        if name and name.lower() not in names:
            names[name.lower()] = name
    return [names[key] for key in sorted(names)]


# ---------------------------------------------------------------------------
# Chat functions
# ---------------------------------------------------------------------------

def add_message(sender_name, sender_role, text):
    """Save one chat message. Returns it as a dictionary."""
    sender_name = " ".join(_clean(sender_name).split())
    sender_role = _clean(sender_role)
    text = _clean(text)

    if not sender_name:
        raise ValueError("Sender name is required.")
    if len(sender_name) > MAX_NAME_LENGTH:
        raise ValueError("Sender name is too long.")
    if sender_role not in VALID_ROLES:
        raise ValueError("Unknown sender role.")
    if not text:
        raise ValueError("Message cannot be empty.")
    if len(text) > MAX_CHAT_LENGTH:
        raise ValueError(
            f"Message is too long (maximum {MAX_CHAT_LENGTH} characters)."
        )

    with db_session() as conn:
        cursor = conn.execute(
            "INSERT INTO messages (sender_name, sender_role, text, sent_at) "
            "VALUES (?, ?, ?, ?)",
            (sender_name, sender_role, text, now_string()),
        )
        row = conn.execute(
            "SELECT * FROM messages WHERE message_id = ?", (cursor.lastrowid,)
        ).fetchone()
        return dict(row)


def get_messages(after_id=0, limit=CHAT_PAGE_LIMIT):
    """
    Return {"messages": [...], "latest_id": N, "reset": True/False}.
      after_id = 0     -> the most recent messages (oldest first)
      after_id = N     -> only messages newer than N
      reset = True     -> the client's after_id was bigger than anything we
                          have (the server's database was replaced), so we
                          sent the recent history instead.
    """
    try:
        after_id = int(after_id)
    except (TypeError, ValueError):
        after_id = 0
    if after_id < 0:
        after_id = 0

    with db_session() as conn:
        latest = conn.execute(
            "SELECT COALESCE(MAX(message_id), 0) FROM messages"
        ).fetchone()[0]
        reset = after_id > latest
        if reset:
            after_id = 0

        if after_id == 0:
            rows = conn.execute(
                "SELECT * FROM (SELECT * FROM messages "
                "ORDER BY message_id DESC LIMIT ?) ORDER BY message_id ASC",
                (limit,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM messages WHERE message_id > ? "
                "ORDER BY message_id ASC LIMIT ?",
                (after_id, limit),
            ).fetchall()
        return {
            "messages": [dict(row) for row in rows],
            "latest_id": latest,
            "reset": reset,
        }


# If you run "python db.py" directly, just create/upgrade the database file.
if __name__ == "__main__":
    init_db()
    print("Database ready:", DB_PATH)