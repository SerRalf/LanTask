"""
client.py - tkinter app for the LAN-Based Group Task Monitoring System (v3).
Run with:  python client.py

Login screen -> Group Leader / Admin window  OR  Member window.
Tabs: Active Tasks, Completed Tasks, Messenger.
"""

import queue
import threading
import time
import traceback
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import font as tkfont
from tkinter import messagebox, ttk

from network_client import (
    CONNECTION_ERROR,
    ConnectionFailed,
    ServerError,
    TaskClient,
)

PRIORITIES = ("Low", "Medium", "High")
STATUSES = ("Pending", "In Progress", "Completed")
MEMBER_STATUSES = ("Pending", "In Progress")     # members cannot complete tasks

ROLE_LABELS = {"leader": "Group Leader / Admin", "member": "Member"}

DEFAULT_HOST = "127.0.0.1"   # use 192.168.1.10 on Laptop 2
DEFAULT_PORT = 5000

MAX_NAME_LENGTH = 50
MAX_NOTE_LENGTH = 300
MAX_CHAT_LENGTH = 500
CHAT_POLL_MS = 3000          # auto-sync the chat every 3 seconds

COLOR_OK = "#1b7f3b"
COLOR_ERROR = "#b3261e"
COLOR_INFO = "#333333"
COLOR_HINT = "#777777"


# ======================================================================
# The application shell: owns the window, the network client, and the
# background-job queue. It shows either the login screen or the main screen.
# ======================================================================
class App:
    def __init__(self, root):
        self.root = root
        root.title("LAN Group Task Monitor")
        root.geometry("1080x800")
        root.minsize(960, 700)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)

        self.host_var = tk.StringVar(value=DEFAULT_HOST)
        self.port_var = tk.StringVar(value=str(DEFAULT_PORT))
        self.client = TaskClient(DEFAULT_HOST, DEFAULT_PORT)

        self.results = queue.Queue()   # background threads put results here
        self.generation = 0            # changes on every screen switch
        self.busy = False              # True while an "exclusive" request runs
        self.frame = None
        self.last_role = "member"
        self.last_name = ""

        root.after(100, self.process_results)
        self.show_login()

    # ---------------- screens ----------------
    def show_login(self):
        self.switch_to(LoginFrame(self))

    def show_main(self, role, name):
        self.switch_to(MainFrame(self, role, name))

    def switch_to(self, frame):
        # Results of requests started by the old screen must be ignored.
        self.generation += 1
        self.busy = False
        self.root.configure(cursor="")
        if self.frame is not None:
            self.frame.destroy()
        self.frame = frame
        frame.grid(row=0, column=0, sticky="nsew")

    # ---------------- server settings ----------------
    def apply_server_settings(self):
        """Read the IP and port boxes. Returns a problem message, or None if OK."""
        host = self.host_var.get().strip()
        port_text = self.port_var.get().strip()
        if not host:
            return "Please type the server IP address."
        if not port_text.isdigit() or not (1 <= int(port_text) <= 65535):
            return "Port must be a number from 1 to 65535."
        self.client.set_server(host, int(port_text))
        return None

    # ---------------- background jobs ----------------
    def run_in_background(self, work, on_done, exclusive=True):
        """
        Run work() in another thread so the window never freezes. When it
        finishes, on_done(result, error) runs on the main thread.
        exclusive=True  -> buttons are disabled while it runs (normal actions)
        exclusive=False -> silent background job (chat sync/send)
        """
        generation = self.generation
        if exclusive:
            self.busy = True
            self.frame.set_busy(True)

        def worker():
            try:
                result = work()
                self.results.put((generation, exclusive, on_done, result, None))
            except Exception as err:
                self.results.put((generation, exclusive, on_done, None, err))

        threading.Thread(target=worker, daemon=True).start()

    def process_results(self):
        """Runs every 100 ms on the main thread: pick up finished jobs."""
        try:
            while True:
                generation, exclusive, on_done, result, error = \
                    self.results.get_nowait()
                if generation != self.generation:
                    continue          # belongs to a screen that is gone
                if exclusive:
                    self.busy = False
                    self.frame.set_busy(False)
                try:
                    on_done(result, error)
                except Exception:
                    traceback.print_exc()
        except queue.Empty:
            pass
        self.root.after(100, self.process_results)


# ======================================================================
# Login screen
# ======================================================================
class LoginFrame(ttk.Frame):
    def __init__(self, app):
        super().__init__(app.root, padding=20)
        self.app = app
        self.busy_flag = False
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        card = ttk.Frame(self)
        card.grid(row=0, column=0)

        self.title_font = tkfont.nametofont("TkDefaultFont").copy()
        self.title_font.configure(size=18, weight="bold")
        ttk.Label(card, text="LAN Group Task Monitor",
                  font=self.title_font).grid(row=0, column=0, pady=(0, 2))
        ttk.Label(card, text="Choose how you want to log in",
                  foreground=COLOR_HINT).grid(row=1, column=0, pady=(0, 12))

        # ---- Server ----
        server_box = ttk.LabelFrame(card, text="Server connection")
        server_box.grid(row=2, column=0, sticky="ew", pady=6)
        ttk.Label(server_box, text="Server IP:").grid(row=0, column=0, padx=(10, 4), pady=8)
        ttk.Entry(server_box, textvariable=app.host_var, width=18).grid(row=0, column=1)
        ttk.Label(server_box, text="Port:").grid(row=0, column=2, padx=(12, 4))
        ttk.Entry(server_box, textvariable=app.port_var, width=7).grid(row=0, column=3, padx=(0, 10))

        # ---- Role ----
        role_box = ttk.LabelFrame(card, text="I am a...")
        role_box.grid(row=3, column=0, sticky="ew", pady=6)
        self.role_var = tk.StringVar(value=app.last_role)
        ttk.Radiobutton(role_box, text="Group Leader / Admin (full control)",
                        variable=self.role_var, value="leader",
                        command=self.on_role_change).grid(row=0, column=0, sticky="w", padx=10, pady=(8, 2))
        ttk.Radiobutton(role_box, text="Member (my own tasks only)",
                        variable=self.role_var, value="member",
                        command=self.on_role_change).grid(row=1, column=0, sticky="w", padx=10, pady=(2, 8))

        # ---- Name / PIN ----
        who_box = ttk.LabelFrame(card, text="Your details")
        who_box.grid(row=4, column=0, sticky="ew", pady=6)
        who_box.columnconfigure(1, weight=1)

        self.name_label = ttk.Label(who_box, text="Your name:")
        self.name_label.grid(row=0, column=0, sticky="e", padx=(10, 6), pady=8)
        self.name_var = tk.StringVar(value=app.last_name)
        self.name_box = ttk.Combobox(who_box, textvariable=self.name_var, width=26)
        self.name_box.grid(row=0, column=1, sticky="ew")
        self.find_button = ttk.Button(who_box, text="Find names", command=self.find_names)
        self.find_button.grid(row=0, column=2, padx=10)

        ttk.Label(who_box, text="Leader PIN:").grid(row=1, column=0, sticky="e", padx=(10, 6), pady=(0, 8))
        self.pin_var = tk.StringVar()
        self.pin_entry = ttk.Entry(who_box, textvariable=self.pin_var, show="*", width=26)
        self.pin_entry.grid(row=1, column=1, sticky="ew", pady=(0, 8))

        self.login_button = ttk.Button(card, text="Log In", command=self.login)
        self.login_button.grid(row=5, column=0, pady=(10, 4), ipadx=20)

        self.message_label = ttk.Label(card, text="", wraplength=420, justify="center")
        self.message_label.grid(row=6, column=0, pady=(6, 0))

        self.name_box.bind("<Return>", lambda e: self.login())
        self.pin_entry.bind("<Return>", lambda e: self.login())
        self.on_role_change()

    def show_message(self, text, color=COLOR_INFO):
        self.message_label.configure(text=text, foreground=color)

    def on_role_change(self):
        leader = self.role_var.get() == "leader"
        if leader:
            self.name_label.configure(text="Your name (shown in chat):")
            if not self.name_var.get().strip():
                self.name_var.set("Leader")
        else:
            self.name_label.configure(text="Your member name:")
            if self.name_var.get().strip() == "Leader":
                self.name_var.set("")
        self.update_controls()
        self.show_message(
            "Members: type your name exactly as the leader wrote it in "
            "'Assigned to'." if not leader else "")

    def update_controls(self):
        member = self.role_var.get() == "member"
        self.login_button.configure(state="disabled" if self.busy_flag else "normal")
        self.find_button.configure(
            state="normal" if (member and not self.busy_flag) else "disabled")
        self.pin_entry.configure(state="disabled" if member else "normal")

    def set_busy(self, busy):
        self.busy_flag = busy
        self.update_controls()
        self.app.root.configure(cursor="watch" if busy else "")

    def show_login_error(self, error):
        if isinstance(error, ConnectionFailed):
            self.show_message(CONNECTION_ERROR, COLOR_ERROR)
            messagebox.showerror("Connection Failed", CONNECTION_ERROR)
        elif isinstance(error, ServerError):
            self.show_message(str(error), COLOR_ERROR)
            messagebox.showwarning("Login failed", str(error))
        else:
            self.show_message(f"Unexpected problem: {error}", COLOR_ERROR)

    def find_names(self):
        if self.app.busy:
            return
        problem = self.app.apply_server_settings()
        if problem:
            self.show_message(problem, COLOR_ERROR)
            return
        self.show_message("Looking for member names...", COLOR_INFO)

        def done(names, error):
            if error:
                self.show_login_error(error)
                return
            self.name_box.configure(values=names)
            if names:
                self.show_message(f"Found {len(names)} name(s). Pick yours from the list.", COLOR_OK)
            else:
                self.show_message("No tasks are assigned yet. Type your name.", COLOR_INFO)

        self.app.run_in_background(self.app.client.list_members, done)

    def login(self):
        if self.app.busy:
            return
        problem = self.app.apply_server_settings()
        if problem:
            self.show_message(problem, COLOR_ERROR)
            return

        role = self.role_var.get()
        name = " ".join(self.name_var.get().split())
        pin = self.pin_var.get() if role == "leader" else ""

        if not name:
            self.show_message("Please enter your name.", COLOR_ERROR)
            return
        if len(name) > MAX_NAME_LENGTH:
            self.show_message(f"Name is too long (maximum {MAX_NAME_LENGTH} characters).", COLOR_ERROR)
            return
        if role == "leader" and not pin:
            self.show_message("Please enter the leader PIN.", COLOR_ERROR)
            return

        self.show_message("Connecting...", COLOR_INFO)

        def done(data, error):
            if error:
                self.show_login_error(error)
                return
            self.app.last_role = data["role"]
            self.app.last_name = data["name"]
            self.app.show_main(data["role"], data["name"])

        self.app.run_in_background(
            lambda: self.app.client.login(role, name, pin), done)


# ======================================================================
# Create / Edit task popup (Group Leader only)
# ======================================================================
class TaskDialog(tk.Toplevel):
    def __init__(self, owner, task=None, member_names=(), default_group=""):
        super().__init__(owner.app.root)
        self.owner = owner
        self.task_id = task["task_id"] if task else None
        editing = task is not None

        self.title(f"Edit Task #{self.task_id}" if editing else "Create New Task")
        self.transient(owner.app.root)
        self.resizable(False, False)

        task = task or {}
        default_deadline = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d")
        self.group_var = tk.StringVar(value=task.get("group_name") or default_group)
        self.title_var = tk.StringVar(value=task.get("title") or "")
        self.assigned_var = tk.StringVar(value=task.get("assigned_to") or "")
        self.priority_var = tk.StringVar(value=task.get("priority") or "Medium")
        self.deadline_var = tk.StringVar(value=task.get("deadline") or default_deadline)

        body = ttk.Frame(self, padding=14)
        body.grid(row=0, column=0)
        body.columnconfigure(1, weight=1)

        ttk.Label(body, text="Group / project name:").grid(row=0, column=0, sticky="e", padx=6, pady=5)
        ttk.Entry(body, textvariable=self.group_var, width=42).grid(row=0, column=1, sticky="ew")

        ttk.Label(body, text="Task title:").grid(row=1, column=0, sticky="e", padx=6, pady=5)
        self.title_entry = ttk.Entry(body, textvariable=self.title_var, width=42)
        self.title_entry.grid(row=1, column=1, sticky="ew")

        ttk.Label(body, text="Assigned to:").grid(row=2, column=0, sticky="e", padx=6, pady=5)
        ttk.Combobox(body, textvariable=self.assigned_var, values=list(member_names),
                     width=40).grid(row=2, column=1, sticky="ew")

        ttk.Label(body, text="Priority:").grid(row=3, column=0, sticky="e", padx=6, pady=5)
        ttk.Combobox(body, textvariable=self.priority_var, values=PRIORITIES,
                     state="readonly", width=14).grid(row=3, column=1, sticky="w")

        ttk.Label(body, text="Deadline (YYYY-MM-DD):").grid(row=4, column=0, sticky="e", padx=6, pady=5)
        ttk.Entry(body, textvariable=self.deadline_var, width=18).grid(row=4, column=1, sticky="w")

        ttk.Label(body, text="Description:").grid(row=5, column=0, sticky="ne", padx=6, pady=5)
        self.description_text = tk.Text(body, height=5, width=42, wrap="word")
        self.description_text.grid(row=5, column=1, sticky="ew", pady=5)
        self.description_text.insert("1.0", task.get("description") or "")

        buttons = ttk.Frame(body)
        buttons.grid(row=6, column=0, columnspan=2, sticky="e", pady=(10, 0))
        self.save_button = ttk.Button(
            buttons, text="Save Changes" if editing else "Create Task", command=self.save)
        self.save_button.pack(side="left", padx=4)
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="left", padx=4)

        self.bind("<Escape>", lambda e: self.destroy())

        # Center over the main window and make it "modal".
        root = owner.app.root
        self.update_idletasks()
        x = root.winfo_rootx() + (root.winfo_width() - self.winfo_width()) // 2
        y = root.winfo_rooty() + (root.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.wait_visibility()
        self.grab_set()
        self.title_entry.focus_set()

    def set_saving(self, saving):
        self.save_button.configure(state="disabled" if saving else "normal")

    def save(self):
        data = {
            "group_name": self.group_var.get().strip(),
            "title": self.title_var.get().strip(),
            "description": self.description_text.get("1.0", "end").strip(),
            "assigned_to": " ".join(self.assigned_var.get().split()),
            "priority": self.priority_var.get().strip(),
            "deadline": self.deadline_var.get().strip(),
        }
        problem = self.owner.check_form(data)
        if problem:
            messagebox.showwarning("Please check your input", problem, parent=self)
            return
        self.owner.save_task(self, self.task_id, data)


# ======================================================================
# The main screen (Leader or Member version, depending on the role)
# ======================================================================
class MainFrame(ttk.Frame):
    def __init__(self, app, role, name):
        super().__init__(app.root)
        self.app = app
        self.client = app.client
        self.role = role
        self.name = name
        self.is_leader = role == "leader"

        self.tasks_by_id = {}
        self.latest_group = ""
        self.last_selected_id = None
        self.busy_flag = False
        self.closed = False

        # chat state
        self.last_message_id = 0
        self.chat_loaded = False
        self.chat_busy = False
        self.send_busy = False
        self.poll_job = None

        self.build_widgets()
        self.after(200, self.start)

    def destroy(self):
        self.closed = True
        if self.poll_job is not None:
            try:
                self.after_cancel(self.poll_job)
            except Exception:
                pass
        super().destroy()

    def start(self):
        if self.closed:
            return
        self.reconnect()
        self.poll_job = self.after(CHAT_POLL_MS, self.poll_chat)

    def run(self, work, on_done):
        """Run a normal (exclusive) background request."""
        self.app.run_in_background(work, on_done, exclusive=True)

    # ==================================================================
    # Building the window
    # ==================================================================
    def build_widgets(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=3)    # notebook
        self.rowconfigure(3, weight=2)    # details panel

        base = tkfont.nametofont("TkDefaultFont")
        self.header_font = base.copy()
        self.header_font.configure(size=11, weight="bold")
        self.bold_font = base.copy()
        self.bold_font.configure(weight="bold")

        # ---------- Header ----------
        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 0))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text=f"Logged in as {self.name}  —  {ROLE_LABELS[self.role]}",
                  font=self.header_font).grid(row=0, column=0, sticky="w")
        ttk.Button(header, text="Switch User / Log Out",
                   command=self.logout).grid(row=0, column=1, sticky="e")

        # ---------- Server bar ----------
        server_frame = ttk.LabelFrame(self, text="Server connection")
        server_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=5)

        ttk.Label(server_frame, text="Server IP:").grid(row=0, column=0, padx=(8, 4), pady=8)
        ttk.Entry(server_frame, textvariable=self.app.host_var, width=18).grid(row=0, column=1)
        ttk.Label(server_frame, text="Port:").grid(row=0, column=2, padx=(12, 4))
        ttk.Entry(server_frame, textvariable=self.app.port_var, width=7).grid(row=0, column=3)

        self.reconnect_button = ttk.Button(server_frame, text="Reconnect", command=self.reconnect)
        self.reconnect_button.grid(row=0, column=4, padx=(12, 4))
        self.refresh_button = ttk.Button(server_frame, text="Refresh Tasks", command=self.refresh_tasks)
        self.refresh_button.grid(row=0, column=5, padx=4)

        self.connection_label = ttk.Label(server_frame, text="● Not connected", foreground=COLOR_ERROR)
        self.connection_label.grid(row=0, column=6, padx=8)

        # ---------- Tabs ----------
        self.notebook = ttk.Notebook(self)
        self.notebook.grid(row=2, column=0, sticky="nsew", padx=10, pady=5)

        self.active_tab = ttk.Frame(self.notebook)
        self.completed_tab = ttk.Frame(self.notebook)
        self.chat_tab = ttk.Frame(self.notebook)
        prefix = "" if self.is_leader else "My "
        self.tab_prefix = prefix
        self.notebook.add(self.active_tab, text=f"{prefix}Active Tasks")
        self.notebook.add(self.completed_tab, text=f"{prefix}Completed Tasks")
        self.notebook.add(self.chat_tab, text="Messenger")

        self.build_active_tab()
        self.build_completed_tab()
        self.build_chat_tab()

        # ---------- Details panel ----------
        self.details_frame = ttk.LabelFrame(
            self, text="Selected task: description, progress note and update log")
        self.details_frame.grid(row=3, column=0, sticky="nsew", padx=10, pady=5)
        self.details_frame.columnconfigure(0, weight=1)
        self.details_frame.rowconfigure(0, weight=1)

        self.details_text = tk.Text(self.details_frame, height=8, wrap="word",
                                    state="disabled", background="#f7f7f7",
                                    relief="flat", padx=8, pady=6)
        details_scroll = ttk.Scrollbar(self.details_frame, orient="vertical",
                                       command=self.details_text.yview)
        self.details_text.configure(yscrollcommand=details_scroll.set)
        self.details_text.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        details_scroll.grid(row=0, column=1, sticky="ns", pady=6, padx=(0, 6))
        self.details_text.tag_configure("heading", font=self.bold_font)
        self.details_text.tag_configure("faint", foreground=COLOR_HINT)

        # ---------- Banner ----------
        self.banner_label = ttk.Label(self, text="", anchor="w")
        self.banner_label.grid(row=4, column=0, sticky="ew", padx=12, pady=(2, 10))

        # Buttons that are disabled while a normal request is running.
        self.buttons.extend([self.reconnect_button, self.refresh_button])

        self.show_details(None)
        self.notebook.bind("<<NotebookTabChanged>>", self.on_tab_changed)

    def build_task_table(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)

        columns = ("id", "group", "title", "assigned", "priority",
                   "deadline", "status", "updated")
        tree = ttk.Treeview(parent, columns=columns, show="headings",
                            height=7, selectmode="browse")
        headings = {
            "id": ("ID", 45), "group": ("Group", 130), "title": ("Title", 220),
            "assigned": ("Assigned to", 110), "priority": ("Priority", 70),
            "deadline": ("Deadline", 90), "status": ("Status", 90),
            "updated": ("Last updated", 140),
        }
        for key, (text, width) in headings.items():
            tree.heading(key, text=text)
            tree.column(key, width=width, anchor="w")
        tree.column("id", anchor="center")
        tree.tag_configure("working", background="#fff4cc")   # In Progress
        tree.tag_configure("done", background="#d9f2de")      # Completed

        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        scrollbar.grid(row=0, column=1, sticky="ns", pady=6, padx=(0, 6))
        tree.bind("<<TreeviewSelect>>", self.on_select)
        return tree

    def build_active_tab(self):
        self.buttons = []
        self.active_tree = self.build_task_table(self.active_tab)

        controls = ttk.Frame(self.active_tab)
        controls.grid(row=1, column=0, columnspan=2, sticky="ew", padx=6, pady=(0, 8))
        controls.columnconfigure(3, weight=1)

        ttk.Label(controls, text="Status:").grid(row=0, column=0, sticky="w")
        self.status_var = tk.StringVar(value="Pending")
        ttk.Combobox(controls, textvariable=self.status_var,
                     values=STATUSES if self.is_leader else MEMBER_STATUSES,
                     state="readonly", width=14).grid(row=0, column=1, padx=6)

        ttk.Label(controls, text="Progress note:").grid(row=0, column=2, padx=(10, 4))
        self.note_var = tk.StringVar()
        ttk.Entry(controls, textvariable=self.note_var).grid(row=0, column=3, sticky="ew")

        hint = (f"What are you doing now? e.g. Done with UI layout, testing LAN "
                f"connection (max {MAX_NOTE_LENGTH} characters)")
        ttk.Label(controls, text=hint, foreground=COLOR_HINT).grid(
            row=1, column=3, sticky="w", pady=(2, 0))

        button_row = ttk.Frame(controls)
        button_row.grid(row=2, column=0, columnspan=4, sticky="ew", pady=(8, 0))

        if self.is_leader:
            create_button = ttk.Button(button_row, text="Create New Task", command=self.create_new)
            create_button.pack(side="left", padx=(0, 6))
            edit_button = ttk.Button(button_row, text="Edit Selected Task", command=self.edit_selected)
            edit_button.pack(side="left", padx=6)
            self.buttons.extend([create_button, edit_button])

        update_button = ttk.Button(button_row, text="Update Status / Post Progress",
                                   command=self.update_status)
        update_button.pack(side="left", padx=6)
        self.buttons.append(update_button)

        if self.is_leader:
            delete_button = ttk.Button(button_row, text="Delete Selected Task",
                                       command=lambda: self.delete_selected(self.active_tree))
            delete_button.pack(side="right")
            self.buttons.append(delete_button)

    def build_completed_tab(self):
        self.completed_tree = self.build_task_table(self.completed_tab)

        controls = ttk.Frame(self.completed_tab)
        controls.grid(row=1, column=0, columnspan=2, sticky="ew", padx=6, pady=(0, 8))

        if self.is_leader:
            back_button = ttk.Button(controls, text="Move Back to Active", command=self.move_back)
            back_button.pack(side="left", padx=(0, 6))
            delete_button = ttk.Button(controls, text="Delete Selected Task",
                                       command=lambda: self.delete_selected(self.completed_tree))
            delete_button.pack(side="right")
            self.buttons.extend([back_button, delete_button])
        else:
            ttk.Label(controls, foreground=COLOR_HINT,
                      text="Completed tasks are read-only. Ask the Group Leader "
                           "if a task needs to be reopened.").pack(side="left")

    def build_chat_tab(self):
        tab = self.chat_tab
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(0, weight=1)

        self.chat_text = tk.Text(tab, wrap="word", state="disabled", height=10,
                                 background="#f7f7f7", relief="flat", padx=8, pady=6)
        chat_scroll = ttk.Scrollbar(tab, orient="vertical", command=self.chat_text.yview)
        self.chat_text.configure(yscrollcommand=chat_scroll.set)
        self.chat_text.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        chat_scroll.grid(row=0, column=1, sticky="ns", pady=6, padx=(0, 6))
        self.chat_text.tag_configure("faint", foreground=COLOR_HINT)
        self.chat_text.tag_configure("leader", foreground="#a3340a", font=self.bold_font)
        self.chat_text.tag_configure("member", foreground="#1a5fb4", font=self.bold_font)
        self.chat_text.tag_configure("me", foreground=COLOR_OK, font=self.bold_font)

        send_row = ttk.Frame(tab)
        send_row.grid(row=1, column=0, columnspan=2, sticky="ew", padx=6)
        send_row.columnconfigure(0, weight=1)
        self.msg_var = tk.StringVar()
        entry = ttk.Entry(send_row, textvariable=self.msg_var)
        entry.grid(row=0, column=0, sticky="ew")
        entry.bind("<Return>", lambda e: self.send_message())
        self.send_button = ttk.Button(send_row, text="Send", command=self.send_message)
        self.send_button.grid(row=0, column=1, padx=(6, 0))

        option_row = ttk.Frame(tab)
        option_row.grid(row=2, column=0, columnspan=2, sticky="ew", padx=6, pady=(6, 8))
        ttk.Button(option_row, text="Sync Now",
                   command=lambda: self.sync_chat(manual=True)).pack(side="left")
        self.auto_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(option_row, text="Auto-sync every 3 seconds",
                        variable=self.auto_var).pack(side="left", padx=12)
        self.chat_status = ttk.Label(option_row, text="", foreground=COLOR_HINT)
        self.chat_status.pack(side="right")

    # ==================================================================
    # Small screen helpers
    # ==================================================================
    def set_banner(self, text, color=COLOR_INFO):
        self.banner_label.configure(text=text, foreground=color)

    def set_connection_state(self, connected):
        if connected:
            self.connection_label.configure(text="● Connected", foreground=COLOR_OK)
        else:
            self.connection_label.configure(text="● Not connected", foreground=COLOR_ERROR)

    def set_busy(self, busy):
        self.busy_flag = busy
        state = "disabled" if busy else "normal"
        for button in self.buttons:
            button.configure(state=state)
        self.app.root.configure(cursor="watch" if busy else "")

    def check_settings(self):
        problem = self.app.apply_server_settings()
        if problem:
            self.set_banner(problem, COLOR_ERROR)
            return False
        return True

    def show_error(self, error, parent=None):
        """Show a clear message for any kind of failure."""
        options = {"parent": parent} if parent is not None else {}
        if isinstance(error, ConnectionFailed):
            self.set_connection_state(False)
            self.set_banner(CONNECTION_ERROR, COLOR_ERROR)
            messagebox.showerror("Connection Failed", CONNECTION_ERROR, **options)
        elif isinstance(error, ServerError):
            self.set_banner(str(error), COLOR_ERROR)
            messagebox.showwarning("Request not accepted", str(error), **options)
        else:
            message = f"Unexpected problem: {error}"
            self.set_banner(message, COLOR_ERROR)
            messagebox.showerror("Unexpected problem", message, **options)

    def logout(self):
        self.client.clear_session()
        self.app.show_login()

    # ---------------- selection and details ----------------
    def current_tree(self):
        tab = self.notebook.select()
        if tab == str(self.active_tab):
            return self.active_tree
        if tab == str(self.completed_tab):
            return self.completed_tree
        return None

    def selected_id(self, tree):
        selection = tree.selection()
        return int(selection[0]) if selection else None

    def selected_task(self, tree):
        task_id = self.selected_id(tree)
        return self.tasks_by_id.get(task_id) if task_id is not None else None

    def on_select(self, event=None):
        tree = event.widget if event is not None else self.current_tree()
        if tree is None:
            return
        task = self.selected_task(tree)
        self.show_details(task)
        if tree is self.active_tree and task is not None:
            allowed = STATUSES if self.is_leader else MEMBER_STATUSES
            if task.get("status") in allowed:
                self.status_var.set(task["status"])
            if task["task_id"] != self.last_selected_id:
                self.note_var.set("")        # a note for one task is not for another
                self.last_selected_id = task["task_id"]

    def on_tab_changed(self, event=None):
        tree = self.current_tree()
        if tree is None:                      # the Messenger tab
            self.details_frame.grid_remove()
            self.rowconfigure(3, weight=0)
            self.set_unread(False)
        else:
            self.details_frame.grid()
            self.rowconfigure(3, weight=2)
            self.show_details(self.selected_task(tree))

    def show_details(self, task):
        """Fill the bottom panel: description, latest note, and update log."""
        box = self.details_text
        box.configure(state="normal")
        box.delete("1.0", "end")

        if task is None:
            box.insert("end", "Select a task in the table to see its description "
                              "and what members are doing.", "faint")
        else:
            box.insert("end",
                       f"#{task.get('task_id')}  {task.get('title')}  —  assigned to "
                       f"{task.get('assigned_to')}  ({task.get('status')})\n\n", "heading")

            box.insert("end", "Description\n", "heading")
            box.insert("end", (task.get("description") or "(no description)") + "\n\n")

            box.insert("end", "Latest progress note\n", "heading")
            note = task.get("progress_note") or ""
            if note:
                box.insert("end", note + "\n\n")
            else:
                box.insert("end", "(no progress note yet)\n\n", "faint")

            box.insert("end", "Update log (newest first)\n", "heading")
            updates = task.get("updates") or []
            if not updates:
                box.insert("end", "(no updates yet)\n", "faint")
            for entry in updates:
                who = entry.get("updated_by") or "Unknown"
                text = entry.get("note") or "(status change only)"
                box.insert("end", f"{entry.get('updated_at')}  [{entry.get('status')}]  "
                                  f"{who}: {text}\n")

        box.configure(state="disabled")
        box.yview_moveto(0)

    # ---------------- filling the tables ----------------
    def fill_tree(self, tree, tasks, keep_id):
        for item in tree.get_children():
            tree.delete(item)
        for task in tasks:
            task_id = task.get("task_id")
            status = task.get("status")
            tag = "done" if status == "Completed" else ("working" if status == "In Progress" else "")
            tree.insert(
                "", "end", iid=str(task_id),
                values=(task_id, task.get("group_name"), task.get("title"),
                        task.get("assigned_to"), task.get("priority"),
                        task.get("deadline"), status, task.get("updated_at")),
                tags=(tag,) if tag else (),
            )
        if keep_id is not None and tree.exists(str(keep_id)):
            tree.selection_set(str(keep_id))
            tree.see(str(keep_id))

    def fill_tables(self, tasks):
        """Split tasks into Active (Pending / In Progress) and Completed."""
        keep_active = self.selected_id(self.active_tree)
        keep_completed = self.selected_id(self.completed_tree)

        self.tasks_by_id = {task["task_id"]: task for task in tasks}
        self.latest_group = tasks[0].get("group_name", "") if tasks else ""
        active = [t for t in tasks if t.get("status") != "Completed"]
        completed = [t for t in tasks if t.get("status") == "Completed"]

        self.fill_tree(self.active_tree, active, keep_active)
        self.fill_tree(self.completed_tree, completed, keep_completed)

        self.notebook.tab(self.active_tab,
                          text=f"{self.tab_prefix}Active Tasks ({len(active)})")
        self.notebook.tab(self.completed_tab,
                          text=f"{self.tab_prefix}Completed Tasks ({len(completed)})")

        tree = self.current_tree()
        if tree is not None:
            self.show_details(self.selected_task(tree))

    def member_names(self):
        names = {}
        for task in self.tasks_by_id.values():
            name = (task.get("assigned_to") or "").strip()
            if name and name.lower() not in names:
                names[name.lower()] = name
        return [names[key] for key in sorted(names)]

    # ==================================================================
    # Connection and task actions
    # ==================================================================
    def reconnect(self):
        if self.app.busy or not self.check_settings():
            return
        self.set_banner("Connecting to the server...", COLOR_INFO)

        def done(result, error):
            if error:
                self.show_error(error)
                return
            self.set_connection_state(True)
            self.refresh_tasks(f"Connected to {self.client.host}:{self.client.port}.")
            self.sync_chat()

        self.run(self.client.ping, done)

    def refresh_tasks(self, success_message=None):
        if self.app.busy or not self.check_settings():
            return
        self.set_banner("Loading tasks...", COLOR_INFO)

        def done(tasks, error):
            if error:
                self.show_error(error)
                return
            self.set_connection_state(True)
            self.fill_tables(tasks)
            suffix = "" if self.is_leader else " assigned to you"
            if success_message:
                text = f"{success_message} {len(tasks)} task(s){suffix} loaded."
            else:
                text = f"Refreshed at {time.strftime('%H:%M:%S')}: {len(tasks)} task(s){suffix}."
            self.set_banner(text, COLOR_OK)

        self.run(self.client.get_tasks, done)

    def check_form(self, data):
        """Return a problem message, or None if the task details look fine."""
        if not data["group_name"]:
            return "Please enter the group / project name."
        if not data["title"]:
            return "Please enter the task title."
        if not data["assigned_to"]:
            return "Please enter who the task is assigned to."
        if data["priority"] not in PRIORITIES:
            return "Please choose a priority."
        if not data["deadline"]:
            return "Please enter a deadline."
        try:
            datetime.strptime(data["deadline"], "%Y-%m-%d")
        except ValueError:
            return "Deadline must be a real date like 2026-12-01 (YYYY-MM-DD)."
        return None

    def warn_no_selection(self):
        self.set_banner("Select a task in the table first.", COLOR_ERROR)
        messagebox.showwarning("No task selected", "Please click a task in the table first.")

    # ---------------- leader: create / edit ----------------
    def create_new(self):
        if self.app.busy:
            return
        TaskDialog(self, None, self.member_names(), self.latest_group)

    def edit_selected(self):
        if self.app.busy:
            return
        task = self.selected_task(self.active_tree)
        if task is None:
            self.warn_no_selection()
            return
        TaskDialog(self, task, self.member_names())

    def save_task(self, dialog, task_id, data):
        """Called by the dialog's Save button (create when task_id is None)."""
        if self.app.busy or not self.check_settings():
            return
        self.set_banner("Saving...", COLOR_INFO)
        dialog.set_saving(True)

        if task_id is None:
            work = lambda: self.client.create_task(data)
            verb = "created"
        else:
            work = lambda: self.client.edit_task(task_id, data)
            verb = "updated"

        def done(task, error):
            dialog_open = bool(dialog.winfo_exists())
            if error:
                if dialog_open:
                    dialog.set_saving(False)
                self.show_error(error, parent=dialog if dialog_open else None)
                return
            if dialog_open:
                dialog.destroy()
            self.refresh_tasks(f"Task #{task['task_id']} {verb} successfully.")

        self.run(work, done)

    # ---------------- leader: delete / move back ----------------
    def delete_selected(self, tree):
        if self.app.busy or not self.check_settings():
            return
        task = self.selected_task(tree)
        if task is None:
            self.warn_no_selection()
            return

        task_id = task["task_id"]
        sure = messagebox.askyesno(
            "Delete task?",
            f"Delete task #{task_id}:\n\"{task.get('title')}\" "
            f"(assigned to {task.get('assigned_to')})?\n\n"
            "Its progress log will also be deleted. This cannot be undone.",
            icon="warning", default="no")
        if not sure:
            return

        self.set_banner("Deleting task...", COLOR_INFO)

        def done(result, error):
            if error:
                self.show_error(error)
                return
            self.refresh_tasks(f"Task #{task_id} deleted.")

        self.run(lambda: self.client.delete_task(task_id), done)

    def move_back(self):
        if self.app.busy or not self.check_settings():
            return
        task = self.selected_task(self.completed_tree)
        if task is None:
            self.warn_no_selection()
            return

        task_id = task["task_id"]
        self.set_banner("Moving task back...", COLOR_INFO)

        def done(updated, error):
            if error:
                self.show_error(error)
                return
            self.refresh_tasks(f"Task #{task_id} moved back to Active Tasks.")

        self.run(lambda: self.client.update_status(
            task_id, "In Progress", "Moved back to active by the leader."), done)

    # ---------------- leader and member: status + progress ----------------
    def update_status(self):
        if self.app.busy or not self.check_settings():
            return
        task = self.selected_task(self.active_tree)
        if task is None:
            self.warn_no_selection()
            return

        task_id = task["task_id"]
        new_status = self.status_var.get()
        note = self.note_var.get().strip()
        allowed = STATUSES if self.is_leader else MEMBER_STATUSES

        if new_status not in allowed:
            self.set_banner("Please choose a status.", COLOR_ERROR)
            return
        if len(note) > MAX_NOTE_LENGTH:
            message = f"Progress note is too long (maximum {MAX_NOTE_LENGTH} characters)."
            self.set_banner(message, COLOR_ERROR)
            messagebox.showwarning("Progress note too long", message)
            return
        if new_status == task.get("status") and not note:
            message = "Choose a different status or write a progress note."
            self.set_banner(message, COLOR_ERROR)
            messagebox.showwarning("Nothing to update", message)
            return

        self.set_banner("Saving progress...", COLOR_INFO)

        def done(updated, error):
            if error:
                self.show_error(error)
                return
            self.note_var.set("")
            if updated.get("status") == "Completed":
                text = f"Task #{task_id} marked Completed and moved to the Completed tab."
            else:
                text = f"Task #{task_id} is now '{updated['status']}'."
                if note:
                    text += " Progress note saved."
            self.refresh_tasks(text)

        self.run(lambda: self.client.update_status(task_id, new_status, note), done)

    # ==================================================================
    # Messenger
    # ==================================================================
    def set_unread(self, unread):
        self.notebook.tab(self.chat_tab, text="Messenger ●" if unread else "Messenger")

    def poll_chat(self):
        """Runs every few seconds: sync the chat quietly if Auto-sync is on."""
        if self.closed:
            return
        if self.auto_var.get():
            self.sync_chat()
        self.poll_job = self.after(CHAT_POLL_MS, self.poll_chat)

    def sync_chat(self, manual=False):
        if self.closed or self.chat_busy:
            return
        problem = self.app.apply_server_settings()
        if problem:
            if manual:
                self.set_banner(problem, COLOR_ERROR)
            return

        self.chat_busy = True
        after_id = self.last_message_id

        def done(data, error):
            self.chat_busy = False
            if error:
                self.chat_status.configure(
                    text="Messenger offline - press Reconnect.", foreground=COLOR_ERROR)
                if isinstance(error, ConnectionFailed):
                    self.set_connection_state(False)
                if manual:
                    self.show_error(error)
                return
            self.set_connection_state(True)
            self.handle_messages(data)
            self.chat_status.configure(
                text=f"Synced at {time.strftime('%H:%M:%S')}", foreground=COLOR_HINT)

        self.app.run_in_background(
            lambda: self.client.get_messages(after_id), done, exclusive=False)

    def is_mine(self, message):
        return (message.get("sender_role") == self.role and
                " ".join(str(message.get("sender_name")).split()).lower() == self.name.lower())

    def handle_messages(self, data):
        messages = data.get("messages", [])
        reset = bool(data.get("reset"))

        if reset:
            self.last_message_id = 0
        self.append_messages(messages, reset)
        if messages:
            self.last_message_id = messages[-1]["message_id"]

        # Show a dot on the tab when someone else wrote while we were elsewhere.
        if self.chat_loaded and not reset:
            from_others = any(not self.is_mine(m) for m in messages)
            if from_others and self.notebook.select() != str(self.chat_tab):
                self.set_unread(True)
        self.chat_loaded = True

    def append_messages(self, messages, reset=False):
        box = self.chat_text
        box.configure(state="normal")
        if reset:
            box.delete("1.0", "end")
        for message in messages:
            if self.is_mine(message):
                tag = "me"
            elif message.get("sender_role") == "leader":
                tag = "leader"
            else:
                tag = "member"
            role_label = "Leader" if message.get("sender_role") == "leader" else "Member"
            box.insert("end", f"[{message.get('sent_at')}] ", "faint")
            box.insert("end", f"{message.get('sender_name')} ({role_label}): ", tag)
            box.insert("end", f"{message.get('text')}\n")
        box.configure(state="disabled")
        if messages:
            box.see("end")

    def send_message(self):
        if self.send_busy:
            return
        text = self.msg_var.get().strip()
        if not text:
            return
        if len(text) > MAX_CHAT_LENGTH:
            self.set_banner(f"Message is too long (maximum {MAX_CHAT_LENGTH} characters).", COLOR_ERROR)
            return
        problem = self.app.apply_server_settings()
        if problem:
            self.set_banner(problem, COLOR_ERROR)
            return

        self.send_busy = True
        self.send_button.configure(state="disabled")

        def done(message, error):
            self.send_busy = False
            self.send_button.configure(state="normal")
            if error:
                self.show_error(error)        # your text stays in the box
                return
            self.msg_var.set("")
            self.set_connection_state(True)
            self.sync_after_send()

        self.app.run_in_background(
            lambda: self.client.send_message(text), done, exclusive=False)

    def sync_after_send(self):
        if self.closed:
            return
        if self.chat_busy:                     # a sync is running; try again shortly
            self.after(600, self.sync_after_send)
        else:
            self.sync_chat()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()