"""
test_db.py - checks that every function in db.py works.
Run with:  python test_db.py
"""

import os
import db

# Use a separate test database so the real tasks.db stays clean.
db.DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_tasks.db")
if os.path.exists(db.DB_PATH):
    os.remove(db.DB_PATH)


def expect_error(error_type, func, *args):
    """Call func and confirm it raises the expected error."""
    try:
        func(*args)
    except error_type as err:
        return str(err)
    raise AssertionError(f"Expected {error_type.__name__} but nothing was raised.")


print("1) Creating the database...")
db.init_db()
assert os.path.exists(db.DB_PATH)
print("   OK - test_tasks.db created")

print("2) Creating a task...")
task = db.create_task("Group Alpha", "Draw ERD", "Make the database diagram",
                      "Maria", "High", "2026-12-01")
assert task["task_id"] == 1
assert task["status"] == "Pending"
assert task["updated_at"]
print("   OK -", task)

print("3) Rapid double-submit is blocked...")
msg = expect_error(db.DuplicateTaskError, db.create_task,
                   "Group Alpha", "Draw ERD", "Make the database diagram",
                   "Maria", "High", "2026-12-01")
print("   OK -", msg)

print("4) A different task is accepted...")
task2 = db.create_task("Group Alpha", "Write report", "", "Juan",
                       "Low", "2026-12-05")
assert task2["task_id"] == 2
print("   OK - task_id", task2["task_id"])

print("5) Invalid input is rejected...")
print("   OK -", expect_error(ValueError, db.create_task,
                             "", "Title", "d", "Maria", "High", "2026-12-01"))
print("   OK -", expect_error(ValueError, db.create_task,
                             "G", "   ", "d", "Maria", "High", "2026-12-01"))
print("   OK -", expect_error(ValueError, db.create_task,
                             "G", "T", "d", "Maria", "Urgent", "2026-12-01"))
print("   OK -", expect_error(ValueError, db.create_task,
                             "G", "T", "d", "Maria", "High", "12/01/2026"))
print("   OK -", expect_error(ValueError, db.create_task,
                             "G", "T", "d", "Maria", "High", "2026-02-31"))

print("6) Reading all tasks...")
tasks = db.get_all_tasks()
assert len(tasks) == 2
print("   OK -", len(tasks), "tasks found")

print("7) Reading one task (and a missing one)...")
assert db.get_task(1)["title"] == "Draw ERD"
assert db.get_task(999) is None
print("   OK")

print("8) Updating status...")
updated = db.update_task_status(1, "In Progress")
assert updated["status"] == "In Progress"
assert db.update_task_status(999, "Completed") is None
print("   OK -", expect_error(ValueError, db.update_task_status, 1, "Done"))

print("9) Deleting a task...")
assert db.delete_task(2) is True
assert db.delete_task(2) is False
assert len(db.get_all_tasks()) == 1
print("   OK")

# Clean up the test database file.
os.remove(db.DB_PATH)
print("\nALL TESTS PASSED - Step 1 is working!")