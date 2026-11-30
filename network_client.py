"""
network_client.py - talks to server.py over TCP.
No tkinter in this file. It only sends requests and returns results.
"""

import json
import socket

CONNECTION_ERROR = (
    "Connection Failed! Please check your network connection or server availability."
)

MAX_REPLY_BYTES = 5 * 1024 * 1024   # refuse replies bigger than 5 MB


class ConnectionFailed(Exception):
    """The server could not be reached, or the connection dropped."""

    def __init__(self, message=CONNECTION_ERROR):
        super().__init__(message)


class ServerError(Exception):
    """The server was reached, but it rejected the request (bad input, etc.)."""


class TaskClient:
    def __init__(self, host="127.0.0.1", port=5000, timeout=5):
        self.host = host
        self.port = port
        self.timeout = timeout   # seconds to wait before giving up
        self.auth = None         # {"role", "name", "pin"} after a successful login

    def set_server(self, host, port):
        """Change which server we talk to (used by the Reconnect button)."""
        self.host = host
        self.port = port

    def clear_session(self):
        """Forget who is logged in (used by Switch User / Log Out)."""
        self.auth = None

    # ------------------------------------------------------------------
    # The one function that does all the networking
    # ------------------------------------------------------------------
    def _send_request(self, request):
        """Send one request dictionary, return the reply dictionary."""
        # After login, every request must say who is asking.
        auth = self.auth   # read once: logout can happen on another thread
        if auth is not None and "auth" not in request:
            request = dict(request, auth=auth)

        buffer = b""
        try:
            with socket.create_connection((self.host, self.port),
                                          timeout=self.timeout) as sock:
                sock.settimeout(self.timeout)
                sock.sendall(json.dumps(request).encode("utf-8") + b"\n")

                while b"\n" not in buffer:
                    chunk = sock.recv(4096)
                    if not chunk:                  # server closed on us
                        raise ConnectionFailed()
                    buffer += chunk
                    if len(buffer) > MAX_REPLY_BYTES:
                        raise ConnectionFailed()
        except (OSError, UnicodeError):
            raise ConnectionFailed()

        line = buffer.split(b"\n", 1)[0]
        try:
            reply = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ConnectionFailed()

        if not isinstance(reply, dict):
            raise ConnectionFailed()

        if not reply.get("ok"):
            raise ServerError(reply.get("error", "The server rejected the request."))
        return reply

    # ------------------------------------------------------------------
    # Friendly functions the GUI will call
    # ------------------------------------------------------------------
    def ping(self):
        """Check that the server is reachable."""
        self._send_request({"action": "ping"})
        return True

    def list_members(self):
        """Names that have tasks assigned (used before login, so no auth)."""
        reply = self._send_request({"action": "list_members"})
        return reply["data"]

    def login(self, role, name, pin=""):
        """Check the details with the server. Returns {"role": ..., "name": ...}."""
        self.clear_session()   # a failed login must not keep the old session
        auth = {"role": role, "name": name, "pin": pin}
        reply = self._send_request({"action": "login", "auth": auth})

        # Use the server's spelling of the role and name if it sends them back.
        data = reply.get("data") or {}
        role = data.get("role", role)
        name = data.get("name", name)
        self.auth = {"role": role, "name": name, "pin": pin}
        return {"role": role, "name": name}

    def create_task(self, data):
        """Send a new task. Returns the saved task (with its task_id)."""
        reply = self._send_request({"action": "create_task", "data": data})
        return reply["data"]

    def edit_task(self, task_id, data):
        """Save changed details for a task. Returns the updated task."""
        reply = self._send_request({
            "action": "EDIT_TASK",
            "task_id": task_id,
            "data": data,
        })
        return reply["data"]

    def get_tasks(self):
        """Return the list of all tasks (each with its recent update log)."""
        reply = self._send_request({"action": "get_tasks"})
        return reply["data"]

    def update_status(self, task_id, new_status, note=""):
        """Change a task's status and/or post a progress note."""
        reply = self._send_request({
            "action": "update_status",
            "task_id": task_id,
            "status": new_status,
            "note": note,
        })
        return reply["data"]

    def delete_task(self, task_id):
        """Delete a task and its update log (leader only)."""
        reply = self._send_request({"action": "delete_task", "task_id": task_id})
        return reply.get("data")

    # ---------------- messenger ----------------
    def get_messages(self, after_id=0):
        """Return {"messages": [...], "reset": bool} with messages after after_id."""
        reply = self._send_request({"action": "get_messages", "after_id": after_id})
        return reply["data"]

    def send_message(self, text):
        """Post a chat message. The server takes the sender from the auth block."""
        reply = self._send_request({"action": "send_message", "text": text})
        return reply.get("data")
