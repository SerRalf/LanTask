"""
server.py - TCP server for the LAN-Based Group Task Monitoring System (v3).

Protocol: newline-delimited JSON. One request per line, one reply per line.
Run with:  python server.py
Stop with: Ctrl+C

Every request (except ping and list_members) carries an "auth" block:
    {"role": "leader", "name": "Prof Reyes", "pin": "leader123"}
    {"role": "member", "name": "Maria"}
The server checks it on EVERY request and enforces what each role may do.
"""

import hmac
import json
import os
import socket
import threading
import traceback

import db

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

HOST = "0.0.0.0"          # listen on all network addresses of this laptop
PORT = 5000
CLIENT_TIMEOUT = 15       # seconds to wait for a client before giving up
MAX_MESSAGE_BYTES = 65536 # refuse absurdly large messages (64 KB)

# The Group Leader PIN. CHANGE THIS before your demo, or set it without editing
# the file (PowerShell):   $env:TASK_LEADER_PIN = "mypin"; python server.py
LEADER_PIN = os.environ.get("TASK_LEADER_PIN", "leader123")


# ---------------------------------------------------------------------------
# Reply helpers
# ---------------------------------------------------------------------------

def ok(data=None, message=""):
    return {"ok": True, "data": data, "message": message}


def fail(error):
    return {"ok": False, "error": error}


def send_json(conn, reply):
    """Turn a reply into one line of JSON ending with \\n and send it."""
    line = json.dumps(reply).encode("utf-8") + b"\n"
    conn.sendall(line)


def read_task_id(request):
    """Return the task_id as a whole number, or None if it is not valid."""
    task_id = request.get("task_id")
    if isinstance(task_id, bool) or not isinstance(task_id, int):
        return None
    return task_id


def same_name(a, b):
    """Compare two names ignoring extra spaces and UPPER/lower case."""
    return " ".join(str(a).split()).lower() == " ".join(str(b).split()).lower()


# ---------------------------------------------------------------------------
# Login check
# ---------------------------------------------------------------------------

def authenticate(request):
    """
    Check the "auth" block of a request.
    Returns (user_dict, None) on success or (None, error_message) on failure.
    """
    auth = request.get("auth")
    if not isinstance(auth, dict):
        return None, "Please log in first."

    role = auth.get("role")
    name = auth.get("name")
    if not isinstance(name, str) or not name.strip():
        return None, "A name is required."
    name = " ".join(name.split())
    if len(name) > db.MAX_NAME_LENGTH:
        return None, f"Name is too long (maximum {db.MAX_NAME_LENGTH} characters)."

    if role == "leader":
        pin = auth.get("pin")
        if not isinstance(pin, str):
            return None, "Incorrect leader PIN."
        # compare_digest compares in constant time (good security habit)
        if not hmac.compare_digest(pin.encode("utf-8"), LEADER_PIN.encode("utf-8")):
            return None, "Incorrect leader PIN."
    elif role != "member":
        return None, "Unknown role."

    return {"role": role, "name": name}, None


# ---------------------------------------------------------------------------
# Request handling (the "brain" - no networking here)
# ---------------------------------------------------------------------------

def handle_request(request):
    """Take a request (a dictionary) and return a reply (a dictionary)."""
    if not isinstance(request, dict):
        return fail("Request must be a JSON object.")

    action = request.get("action")
    if not isinstance(action, str):
        return fail("Unknown action.")
    action = action.strip().lower()

    # --- No login needed ---------------------------------------------------
    if action == "ping":
        return ok(message="pong")

    if action == "list_members":
        return ok(db.list_members())

    # --- Everything else needs a valid login --------------------------------
    user, problem = authenticate(request)
    if user is None:
        return fail(problem)

    is_leader = user["role"] == "leader"
    who = f"{user['name']} ({'Leader' if is_leader else 'Member'})"

    if action == "login":
        return ok({"role": user["role"], "name": user["name"]}, "Logged in.")

    # --- Viewing tasks -------------------------------------------------------
    if action == "get_tasks":
        # A member only ever receives the tasks assigned to them.
        if is_leader:
            return ok(db.get_all_tasks())
        return ok(db.get_all_tasks(user["name"]))

    # --- Chat ----------------------------------------------------------------
    if action == "send_message":
        text = request.get("text")
        if not isinstance(text, str):
            return fail("Message must be text.")
        try:
            message = db.add_message(user["name"], user["role"], text)
        except ValueError as err:
            return fail(str(err))
        return ok(message, "Message sent.")

    if action == "get_messages":
        after_id = request.get("after_id", 0)
        if isinstance(after_id, bool) or not isinstance(after_id, int):
            after_id = 0
        return ok(db.get_messages(after_id))

    # --- Updating status / progress (leader: any, member: own tasks only) ----
    if action == "update_status":
        task_id = read_task_id(request)
        if task_id is None:
            return fail("task_id must be a whole number.")
        note = request.get("note", "")
        if note is None:
            note = ""
        if not isinstance(note, str):
            return fail("Progress note must be text.")
        new_status = request.get("status")
        if not isinstance(new_status, str):
            return fail("Status must be text.")
        new_status = new_status.strip()

        task = db.get_task(task_id)
        if task is None:
            return fail("Task not found.")

        if not is_leader:
            if not same_name(task["assigned_to"], user["name"]):
                return fail("You can only update tasks assigned to you.")
            if task["status"] == "Completed":
                return fail("This task is already completed. Ask the Group "
                            "Leader to move it back if more work is needed.")
            if new_status == "Completed":
                return fail("Only the Group Leader can mark a task as Completed.")

        try:
            updated = db.update_task_status(task_id, new_status, note, who)
        except ValueError as err:
            return fail(str(err))
        if updated is None:
            return fail("Task not found.")
        return ok(updated, "Status updated.")

    # --- Leader-only actions -------------------------------------------------
    if action in ("create_task", "edit_task", "delete_task"):
        if not is_leader:
            return fail("Only the Group Leader can create, edit, or delete tasks.")

        if action == "create_task":
            data = request.get("data")
            if not isinstance(data, dict):
                return fail("Missing task details.")
            try:
                task = db.create_task(
                    data.get("group_name"), data.get("title"),
                    data.get("description"), data.get("assigned_to"),
                    data.get("priority"), data.get("deadline"),
                    created_by=who,
                )
            except db.DuplicateTaskError as err:
                return fail(str(err))
            except ValueError as err:
                return fail(str(err))
            return ok(task, "Task created successfully.")

        task_id = read_task_id(request)
        if task_id is None:
            return fail("task_id must be a whole number.")

        if action == "edit_task":
            data = request.get("data")
            if not isinstance(data, dict):
                return fail("Missing task details.")
            try:
                task = db.edit_task(
                    task_id,
                    data.get("group_name"), data.get("title"),
                    data.get("description"), data.get("assigned_to"),
                    data.get("priority"), data.get("deadline"),
                    edited_by=who,
                )
            except ValueError as err:
                return fail(str(err))
            if task is None:
                return fail("Task not found.")
            return ok(task, "Task updated successfully.")

        # action == "delete_task"
        if db.delete_task(task_id):
            return ok({"task_id": task_id}, "Task deleted.")
        return fail("Task not found.")

    return fail("Unknown action.")


# ---------------------------------------------------------------------------
# One thread runs this function for each connected client
# ---------------------------------------------------------------------------

def handle_client(conn, addr):
    """Read newline-terminated messages from one client and answer each."""
    print(f"[+] Connected: {addr[0]}:{addr[1]}")
    conn.settimeout(CLIENT_TIMEOUT)
    buffer = b""

    try:
        while True:
            while b"\n" not in buffer:
                chunk = conn.recv(4096)
                if not chunk:          # empty = the client closed the connection
                    return
                buffer += chunk
                if len(buffer) > MAX_MESSAGE_BYTES:
                    send_json(conn, fail("Message too large."))
                    return

            line, buffer = buffer.split(b"\n", 1)
            line = line.strip()
            if not line:
                continue

            try:
                request = json.loads(line.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                send_json(conn, fail("Invalid message format."))
                continue

            try:
                reply = handle_request(request)
            except Exception:
                traceback.print_exc()
                reply = fail("Server error. Please try again.")

            send_json(conn, reply)

    except socket.timeout:
        print(f"[-] Timed out (idle): {addr[0]}:{addr[1]}")
    except OSError as err:
        print(f"[-] Connection problem with {addr[0]}:{addr[1]}: {err}")
    finally:
        conn.close()
        print(f"[-] Disconnected: {addr[0]}:{addr[1]}")


# ---------------------------------------------------------------------------
# Main: start listening
# ---------------------------------------------------------------------------

def main():
    db.init_db()

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    try:
        server.bind((HOST, PORT))
    except OSError as err:
        print(f"Could not start the server on port {PORT}: {err}")
        print("Is another copy of server.py already running?")
        return

    server.listen(5)
    server.settimeout(1.0)   # wake up every second so Ctrl+C works on Windows

    print(f"Server running on port {PORT}. Database: {db.DB_PATH}")
    if LEADER_PIN == "leader123":
        print("NOTE: the leader PIN is still the default 'leader123'. Change it.")
    print("Press Ctrl+C to stop.")

    try:
        while True:
            try:
                conn, addr = server.accept()
            except socket.timeout:
                continue
            thread = threading.Thread(
                target=handle_client, args=(conn, addr), daemon=True
            )
            thread.start()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        server.close()


if __name__ == "__main__":
    main()