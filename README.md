**LanTask** --- LAN-Based Group Task Monitoring System

**LanTask** is a desktop app made with Python for managing group tasks over a local area network (LAN). A Group Leader can assign and track tasks, Members can post progress updates, and everyone can chat in a built-in messenger. It was designed to run on **two laptops connected directly by an Ethernet cable, with no internet needed**.

## Features

- **Two logins:** Group Leader / Admin and Member
- **Group Leader / Admin:** create, edit, and delete tasks (with a confirmation before deleting), update any status including `Completed`, and view every member's progress notes and update log
- **Member:** sees only the tasks assigned to them, can set `Pending` or `In Progress`, and can post a progress note describing what they are doing
- **Active and Completed tabs:** tasks move to the Completed tab when the leader marks them `Completed`, and the leader can move them back
- **Group Messenger:** a shared chat saved in the database, with Sync Now and an Auto-sync option (every 3 seconds)
- **Saved data:** everything is stored in a local SQLite database (`tasks.db`) on the server laptop
- **Friendly errors:** if the server cannot be reached, the app shows `Connection Failed! Please check your network connection or server availability.` and the **Reconnect** button lets you try again without restarting

## Task Fields

| Field | Description |
|---|---|
| `task_id` | Unique ID |
| `group_name` | Group or project name |
| `title` | Task title |
| `description` | Task description |
| `assigned_to` | Assigned member |
| `priority` | `Low`, `Medium`, or `High` |
| `deadline` | Deadline in `YYYY-MM-DD` format |
| `status` | `Pending`, `In Progress`, or `Completed` |
| `updated_at` | Date and time of the last update |
| `progress_note` | The latest note about what the member is doing |

## Who Can Do What

The server checks the role on every request, so a member cannot bypass the rules even by changing the client code.

| Action | Group Leader / Admin | Member |
|---|---|---|
| View tasks | All tasks | Only tasks assigned to them |
| Create, edit, delete tasks | Yes | No |
| Set status to `Completed` | Yes | No |
| Set `Pending` / `In Progress` and post notes | Yes | Yes (own tasks only) |
| Move a completed task back to active | Yes | No |
| Use the Messenger | Yes | Yes |

## How It Works

- **Client and server:** `server.py` runs on one laptop and listens on TCP port `5000`. Each `client.py` window connects to it.
- **Messages:** the client and server send each other one line of JSON per message, ending with a newline (`\n`). This keeps messages from getting mixed up when they travel over TCP.
- **Threads and locks:** the server uses one thread per connected client. A `threading.Lock()` makes sure only one thread uses the SQLite database at a time.
- **Timeouts:** sockets use timeouts, so a dropped connection never freezes the server or the window.
- **Responsive window:** the `tkinter` client does its network work in background threads, so the window never freezes while waiting for the server.
- **Database tables:** `tasks` (the tasks), `task_updates` (the progress log, including who wrote each entry), and `messages` (the chat history).
- **Upgrade friendly:** if you have an older `tasks.db`, the server upgrades it automatically without deleting your tasks.

## Project Files

```
LanTask/
├── db.py              # SQLite database and helper functions
├── server.py          # TCP server, login checks, and role rules
├── network_client.py  # Client networking (sends requests to the server)
├── client.py          # tkinter app (login screen, Leader and Member windows)
└── test_v3.py         # Automatic tests (no network needed)
```

`tasks.db` is created automatically the first time you run `server.py`.

## Requirements

- Windows laptop (the commands below are for Windows PowerShell)
- Python 3.8 or newer, installed with **tcl/tk** (needed for `tkinter`)
- Visual Studio Code
- No extra packages to install. Everything uses the Python standard library.

## Setup in Visual Studio Code (Step by Step)

### 1. Install Python

1. Download Python from https://www.python.org/downloads/
2. In the installer, tick **Add python.exe to PATH**. Under Optional Features, keep **tcl/tk and IDLE** ticked.
3. Open PowerShell and check the installation:

```
python --version
python -c "import tkinter; print('tkinter ok')"
```

You should see a version number and then `tkinter ok`.

### 2. Install Visual Studio Code

1. Download it from https://code.visualstudio.com/
2. Open VS Code, click the **Extensions** icon (left sidebar), search for **Python** (by Microsoft), and click **Install**.

### 3. Get the project files

1. On this GitHub page, click **Code**, then **Download ZIP**, and extract it. (You can also clone it with `git clone https://github.com/YOUR-USERNAME/YOUR-REPO-NAME.git`.)
2. Put the files in a simple folder such as `C:\LanTask`.

> **Tip:** Avoid folders inside `Documents` or OneDrive. During our testing, SQLite could not create `tasks.db` in a `Documents` folder (`unable to open database file`), and moving the project to `C:\LanTask` fixed it.

### 4. Open the folder in VS Code

1. In VS Code, click **File > Open Folder...** and choose `C:\LanTask`.
2. Open the terminal with **Terminal > New Terminal**. The prompt should show `PS C:\LanTask>`.

### 5. Run the automatic tests (optional but recommended)

```
python test_v3.py
```

You should see numbered steps and then `ALL VERSION 3 TESTS PASSED!`. This test does not need the server to be running.

### 6. Start the server

```
python server.py
```

You should see `Server running on port 5000.` Leave this terminal open. If Windows shows a Firewall popup, click **Allow access** for private networks.

### 7. Start the client

Click the **+** button in the VS Code terminal panel to open a second terminal, then run:

```
python client.py
```

Run this command in more terminals to open more client windows. Use the terminal to start the programs instead of VS Code's Run button, so the right folder is always used.

## Quick Test on One Laptop

1. Keep the Server IP as `127.0.0.1` and the port as `5000`.
2. **Leader window:** choose **Group Leader / Admin**, type a name, and enter the PIN (default: `leader123`).
3. Click **Create New Task** and assign it to a member name, for example `Maria`.
4. **Second client window:** choose **Member** and type the same name (`Maria`), or click **Find names** and pick it from the list. The name must match the **Assigned to** field (capital letters do not matter).
5. As the member, select the task, choose `In Progress`, write a progress note, and click **Update Status / Post Progress**.
6. As the leader, click **Refresh Tasks** and select the task. You will see the note and the update log with who wrote each entry.
7. As the leader, set the task to `Completed`. It moves to the **Completed Tasks** tab.
8. Use the **Messenger** tab in both windows to chat.

### Changing the Leader PIN

The default PIN is `leader123`. Please change it before a demo. Either edit `LEADER_PIN` near the top of `server.py`, or start the server like this:

```
$env:TASK_LEADER_PIN = "mypin"
python server.py
```

## Connecting Two Laptops Directly (No Wi-Fi, No Internet)

You only need one Ethernet cable between the two laptops. Most modern laptops detect the cable type automatically, so a normal cable works. A crossover cable is only needed for very old network cards.

| | Laptop 1 (Server and Leader) | Laptop 2 (Member) |
|---|---|---|
| IP address | `192.168.1.10` | `192.168.1.11` |
| Subnet mask | `255.255.255.0` | `255.255.255.0` |
| Default gateway | leave empty | leave empty |
| DNS | leave empty | leave empty |

Put `server.py`, `db.py`, `network_client.py`, and `client.py` on Laptop 1. Laptop 2 only needs `network_client.py` and `client.py` (plus Python with tkinter).

### Step 1: Cable and Wi-Fi

1. Plug the Ethernet cable into both laptops.
2. Turn off Wi-Fi on both laptops.
3. Wait up to 30 seconds. The Ethernet adapter may say **Unidentified network**, which is normal because there is no router.

### Step 2: Set the static IP addresses (on each laptop)

1. Press `Win + R`, type `ncpa.cpl`, and press Enter.
2. Right-click **Ethernet**, choose **Properties**, select **Internet Protocol Version 4 (TCP/IPv4)**, and click **Properties**.
3. Choose **Use the following IP address** and enter the values from the table above.
4. Click OK. Then run `ipconfig` to check that the address is correct.

### Step 3: Allow the app through Windows Firewall

Open PowerShell **as Administrator**.

On **Laptop 1** (the server), allow port 5000:

```
New-NetFirewallRule -DisplayName "LAN Task Monitor 5000" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow -RemoteAddress 192.168.1.0/24 -Profile Any
```

On **both laptops**, allow ping so you can test the cable:

```
New-NetFirewallRule -DisplayName "LAN Ping Allow" -Direction Inbound -Protocol ICMPv4 -IcmpType 8 -Action Allow -RemoteAddress 192.168.1.0/24 -Profile Any
```

### Step 4: Test with ping (before running the app)

On Laptop 2:

```
ping 192.168.1.10
```

On Laptop 1:

```
ping 192.168.1.11
```

You should see `Reply from ...` and `0% loss`. Do not continue until ping works.

### Step 5: Start the server and test the port

On Laptop 1:

```
cd C:\LanTask
python server.py
```

On Laptop 2, check that the port is reachable:

```
Test-NetConnection 192.168.1.10 -Port 5000
```

You should see `TcpTestSucceeded : True`.

### Step 6: Start the clients

- **Laptop 1:** run `python client.py`, use Server IP `127.0.0.1`, and log in as **Group Leader / Admin**.
- **Laptop 2:** run `python client.py`, set Server IP to `192.168.1.10` and Port to `5000`, and log in as **Member**.

### Step 7: Reconnecting after an error

If the cable is unplugged or the server stops, the app shows `Connection Failed! Please check your network connection or server availability.` Fix the problem, then click **Reconnect**. The app checks the server again and reloads the tasks and the chat.

### Cleaning up after the demo

Set both Ethernet adapters back to **Obtain an IP address automatically**, turn Wi-Fi back on, and remove the firewall rules (PowerShell as Administrator):

```
Remove-NetFirewallRule -DisplayName "LAN Task Monitor 5000"
Remove-NetFirewallRule -DisplayName "LAN Ping Allow"
```

## Test Checklist

| # | Test | Expected result |
|---|---|---|
| 1 | Leader login with a wrong PIN | "Incorrect leader PIN." |
| 2 | Leader creates a task for a member | Task appears in Active Tasks |
| 3 | Member logs in with that name | Sees only their own tasks, and has no Create, Edit, or Delete buttons |
| 4 | Member posts a status and note | Leader sees it after Refresh Tasks, with the member's name in the log |
| 5 | Leader sets a task to `Completed` | Task moves to the Completed Tasks tab |
| 6 | Leader clicks Move Back to Active | Task returns to Active Tasks |
| 7 | Leader edits a task | Changes show in the table and the log |
| 8 | Leader deletes a task, clicks No, then Yes | Nothing happens on No; the task is removed on Yes |
| 9 | Send messages in the Messenger | The other window receives them, and history stays after reopening |
| 10 | Empty title, bad deadline, or no task selected | Warning popup, nothing saved |
| 11 | Double-click Create Task quickly | Only one task is saved |
| 12 | Unplug the cable or stop the server, then click Refresh Tasks | Connection Failed message, and the window stays responsive |
| 13 | Restore the connection and click Reconnect | Shows `Connected` and reloads the data |
| 14 | Restart `server.py` | Tasks, notes, and chat history are still there |

## Troubleshooting

| Problem | What to try |
|---|---|
| `unable to open database file` | Move the project to a simple folder like `C:\LanTask` (not Documents or OneDrive) |
| `can't open file ... No such file or directory` | Your terminal is in a different folder. Run `cd C:\LanTask` first |
| The app looks like an older version, or shows `'TaskClient' object has no attribute 'login'` | Some files are from an older version. Make sure `db.py`, `server.py`, `network_client.py`, and `client.py` are all the latest ones in the same folder, and restart the server |
| `No module named 'tkinter'` | Re-run the Python installer, choose **Modify**, and tick **tcl/tk and IDLE** |
| `Could not start the server on port 5000` | Another `server.py` is already running. Close it first |
| Ping says `Destination host unreachable` | Check the cable, that Wi-Fi is off, and that both IP addresses and subnet masks are correct |
| Ping works but `TcpTestSucceeded : False` | Start the server, and check that the port 5000 firewall rule exists on Laptop 1 |
| Member sees no tasks | The member name must match **Assigned to**. Use **Find names** to pick it |

## Limitations

- Messages and the leader PIN are not encrypted. This is fine for an isolated classroom cable, but not for a real network.
- Members log in by name only, with no password.
- If two people edit the same task at the same time, the last save wins.
- The Messenger is one shared group chat. There are no private messages.
- The progress log shows the 10 most recent entries per task, but the database keeps all of them.
