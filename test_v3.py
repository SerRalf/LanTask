"""
test_v3.py - automatic checks for Version 3 (roles, delete, chat, upgrade).
Run with:  python test_v3.py      (server.py does NOT need to be running)
"""

import os
import sqlite3

import db
import server

TEST_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_v3.db")
db.DB_PATH = TEST_DB   # never touch the real tasks.db

LEADER = {"role": "leader", "name": "Prof Reyes", "pin": server.LEADER_PIN}
MARIA = {"role": "member", "name": "Maria"}
JUAN = {"role": "member", "name": "Juan"}


def fresh():
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


def call(action, auth=None, **fields):
    request = {"action": action}
    request.update(fields)
    if auth is not None:
        request["auth"] = auth
    return server.handle_request(request)


def task_data(title, assigned, priority="Medium"):
    return {"group_name": "Group Alpha", "title": title, "description": "desc",
            "assigned_to": assigned, "priority": priority, "deadline": "2026-12-20"}


def must_ok(reply):
    assert reply["ok"] is True, reply
    return reply["data"]


def must_fail(reply, text=None):
    assert reply["ok"] is False, reply
    if text:
        assert text in reply["error"], reply
    return reply["error"]


try:
    # ------------------------------------------------------------------
    print("1) A version-2 database is upgraded without losing data...")
    fresh()
    old = sqlite3.connect(TEST_DB)
    old.execute("""CREATE TABLE tasks (
        task_id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_name TEXT NOT NULL, title TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '', assigned_to TEXT NOT NULL,
        priority TEXT NOT NULL CHECK (priority IN ('Low','Medium','High')),
        deadline TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Pending'
            CHECK (status IN ('Pending','In Progress','Completed')),
        updated_at TEXT NOT NULL,
        progress_note TEXT NOT NULL DEFAULT '')""")
    old.execute("""CREATE TABLE task_updates (
        update_id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_id INTEGER NOT NULL, status TEXT NOT NULL,
        note TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL)""")
    old.execute("INSERT INTO tasks (group_name,title,description,assigned_to,"
                "priority,deadline,status,updated_at,progress_note) VALUES "
                "('Old','Old task','x','Ana','Low','2026-12-01','Pending',"
                "'2026-11-01 10:00:00','old note')")
    old.execute("INSERT INTO task_updates (task_id,status,note,updated_at) "
                "VALUES (1,'Pending','Task created.','2026-11-01 10:00:00')")
    old.commit()
    old.close()

    db.init_db()
    migrated = db.get_task(1)
    assert migrated["progress_note"] == "old note"
    assert migrated["updates"][0]["updated_by"] == ""
    with db.db_session() as conn:
        conn.execute("SELECT COUNT(*) FROM messages").fetchone()
    print("   OK - old task kept; updated_by column and messages table added")

    # ------------------------------------------------------------------
    print("2) Login rules...")
    fresh()
    db.init_db()
    assert must_ok(call("ping")) is None
    assert must_ok(call("login", LEADER)) == {"role": "leader", "name": "Prof Reyes"}
    assert must_ok(call("login", MARIA)) == {"role": "member", "name": "Maria"}
    must_fail(call("login", {"role": "leader", "name": "Prof", "pin": "wrong"}), "PIN")
    must_fail(call("login", {"role": "leader", "name": "Prof"}), "PIN")
    must_fail(call("login", {"role": "admin", "name": "X"}), "Unknown role")
    must_fail(call("login", {"role": "member", "name": "   "}), "name is required")
    must_fail(call("get_tasks"), "log in")
    print("   OK")

    # ------------------------------------------------------------------
    print("3) Only the leader can create tasks...")
    t1 = must_ok(call("create_task", LEADER, data=task_data("Design UI", "Maria")))
    t2 = must_ok(call("create_task", LEADER, data=task_data("Write docs", "Maria")))
    t3 = must_ok(call("create_task", LEADER, data=task_data("Test LAN", "Juan")))
    must_fail(call("create_task", MARIA, data=task_data("Sneaky task", "Maria")),
              "Only the Group Leader")
    must_fail(call("create_task", LEADER, data=task_data("", "Maria")), "title")
    assert db.get_task(t1["task_id"])["updates"][0]["updated_by"] == "Prof Reyes (Leader)"
    print("   OK")

    print("4) Members only see their own tasks...")
    assert len(must_ok(call("get_tasks", MARIA))) == 2
    assert len(must_ok(call("get_tasks", JUAN))) == 1
    assert len(must_ok(call("get_tasks", {"role": "member", "name": "maria"}))) == 2
    assert len(must_ok(call("get_tasks", {"role": "member", "name": "Nobody"}))) == 0
    assert len(must_ok(call("get_tasks", LEADER))) == 3
    assert must_ok(call("list_members")) == ["Juan", "Maria"]
    print("   OK")

    print("5) Member progress rules...")
    updated = must_ok(call("update_status", MARIA, task_id=t1["task_id"],
                           status="In Progress",
                           note="Done with UI layout, testing LAN connection"))
    assert updated["status"] == "In Progress"
    assert updated["progress_note"].startswith("Done with UI layout")
    assert db.get_task(t1["task_id"])["updates"][0]["updated_by"] == "Maria (Member)"
    must_fail(call("update_status", MARIA, task_id=t3["task_id"],
                   status="In Progress"), "assigned to you")
    must_fail(call("update_status", MARIA, task_id=t1["task_id"],
                   status="Completed"), "Only the Group Leader")
    must_fail(call("update_status", MARIA, task_id="1", status="Pending"), "whole number")
    must_fail(call("update_status", MARIA, task_id=99999, status="Pending"), "not found")
    print("   OK")

    print("6) Completing a task and moving it back (leader)...")
    done = must_ok(call("update_status", LEADER, task_id=t1["task_id"],
                        status="Completed", note="Approved"))
    assert done["status"] == "Completed"
    must_fail(call("update_status", MARIA, task_id=t1["task_id"],
                   status="In Progress", note="more"), "already completed")
    back = must_ok(call("update_status", LEADER, task_id=t1["task_id"],
                        status="In Progress", note="Moved back to active by the leader."))
    assert back["status"] == "In Progress"
    print("   OK")

    print("7) Editing is leader-only...")
    must_fail(call("EDIT_TASK", MARIA, task_id=t1["task_id"],
                   data=task_data("Hacked", "Maria")), "Only the Group Leader")
    edited = must_ok(call("EDIT_TASK", LEADER, task_id=t1["task_id"],
                          data=task_data("Design UI v2", "Maria", "High")))
    assert edited["title"] == "Design UI v2" and edited["priority"] == "High"
    must_fail(call("EDIT_TASK", LEADER, task_id=t1["task_id"],
                   data=task_data("   ", "Maria")), "title")
    print("   OK")

    print("8) Deleting is leader-only and removes the log...")
    must_fail(call("delete_task", MARIA, task_id=t2["task_id"]), "Only the Group Leader")
    must_ok(call("delete_task", LEADER, task_id=t2["task_id"]))
    must_fail(call("delete_task", LEADER, task_id=t2["task_id"]), "not found")
    must_fail(call("delete_task", LEADER, task_id="2"), "whole number")
    with db.db_session() as conn:
        left = conn.execute("SELECT COUNT(*) FROM task_updates WHERE task_id = ?",
                            (t2["task_id"],)).fetchone()[0]
    assert left == 0
    assert len(must_ok(call("get_tasks", LEADER))) == 2
    print("   OK")

    print("9) Messenger...")
    m1 = must_ok(call("send_message", LEADER, text="Hello team"))
    m2 = must_ok(call("send_message", MARIA, text="Working on the UI"))
    assert m1["sender_role"] == "leader" and m2["sender_name"] == "Maria"

    data = must_ok(call("get_messages", MARIA, after_id=0))
    assert [m["text"] for m in data["messages"]] == ["Hello team", "Working on the UI"]
    assert data["reset"] is False

    data = must_ok(call("get_messages", LEADER, after_id=m1["message_id"]))
    assert [m["text"] for m in data["messages"]] == ["Working on the UI"]

    data = must_ok(call("get_messages", LEADER, after_id=m2["message_id"]))
    assert data["messages"] == []

    data = must_ok(call("get_messages", LEADER, after_id=999))
    assert data["reset"] is True and len(data["messages"]) == 2

    must_fail(call("send_message", MARIA, text="   "), "empty")
    must_fail(call("send_message", MARIA, text="x" * 501), "too long")
    must_fail(call("send_message", None, text="hi"), "log in")
    print("   OK")

    print("\nALL VERSION 3 TESTS PASSED!")

finally:
    fresh()