# LanTask: LAN-Based Group Task Monitoring System

**LanTask** is a desktop app made with Python for managing group tasks over a local area network (LAN). A Group Leader can assign and track tasks, Members can post progress updates, and everyone can chat in a built-in messenger. It was designed to run on **two laptops connected directly by an Ethernet cable, with no internet needed**.

> **Important rule for every terminal:** each time you open a new terminal (PowerShell or the VS Code terminal) to run a project file, first type `cd C:\LanTask` and press Enter. The prompt should then show `PS C:\LanTask>`. If you skip this, Python will say it cannot find `server.py` or `client.py`, or it may use the wrong files. This applies to the server terminal, every client terminal, and the test terminal, on both laptops.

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

## Which Files Go on Each Laptop

Only Laptop 1 runs the server and the database, so it needs more files than Laptop 2. Both laptops put their files in a folder named `C:\LanTask`.

| File | Laptop 1 (Server and Leader) | Laptop 2 (Member) | What it does |
|---|---|---|---|
| `server.py` | Yes | No | Runs the server |
| `db.py` | Yes | No | Handles the database (used by the server) |
| `network_client.py` | Yes | **Yes** | Lets the app talk to the server |
| `client.py` | Yes | **Yes** | The app window (login, tasks, messenger) |
| `test_v3.py` | Optional | No | Automatic tests |
| `tasks.db` | Created automatically | Never needed | Stored tasks and chat (do not copy it) |
| `README.md` | Not needed | Not needed | This guide |

**In short:**

- **Laptop 1 downloads 4 files:** `server.py`, `db.py`, `network_client.py`, `client.py` (plus `test_v3.py` if you want to run the tests).
- **Laptop 2 downloads 2 files:** `network_client.py` and `client.py`.

Both laptops also need Python installed with **tcl/tk**. Laptop 2 does not need `server.py`, `db.py`, or a database, because all the data stays on Laptop 1. VS Code is optional on Laptop 2. You can run the app from any PowerShell window.

### How to get the files onto each laptop

Your laptops will have **no internet** during the Ethernet demo, so get the files **before** you switch Wi-Fi off, or use a USB flash drive.

**Option A: download the whole project (easiest)**

1. On the GitHub page, click **Code**, then **Download ZIP**.
2. Extract the ZIP and copy the files you need into `C:\LanTask`. Laptop 1 copies the 4 files listed above, and Laptop 2 copies only `network_client.py` and `client.py`.

**Option B: download only the files you need (good for Laptop 2)**

1. On the GitHub page, click a file name, such as `client.py`.
2. Click the **Download raw file** icon (the download arrow at the top right of the file view).
3. Save it into `C:\LanTask`. Repeat for each file.

**Option C: USB flash drive (no internet needed)**

Copy the files from Laptop 1's `C:\LanTask` onto a flash drive, then paste `network_client.py` and `client.py` into `C:\LanTask` on Laptop 2.

> If you create the `C:\LanTask` folder yourself, right-click in `C:\`, choose **New > Folder**, and name it `LanTask`.

## Requirements

- Windows laptop (the commands below are for Windows PowerShell)
- Python 3.8 or newer, installed with **tcl/tk** (needed for `tkinter`)
- Visual Studio Code (recommended on Laptop 1)
- No extra packages to install. Everything uses the Python standard library.

## Setup in Visual Studio Code (Step by Step)

> **Reminder:** run `cd C:\LanTask` first in every terminal before the `python` commands below. These steps are for Laptop 1. Laptop 2 only needs steps 1 and 3 (see the table above for its two files).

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
2. Put the files in a simple folder named `C:\LanTask`. Check the **Which Files Go on Each Laptop** section to see which files your laptop needs.

> **Tip:** Avoid folders inside `Documents` or OneDrive. During our testing, SQLite could not create `tasks.db` in a `Documents` folder (`unable to open database file`), and moving the project to `C:\LanTask` fixed it.

### 4. Open the folder in VS Code

1. In VS Code, click **File > Open Folder...** and choose `C:\LanTask`.
2. Open the terminal with **Terminal > New Terminal**.
3. Check the prompt. It should show `PS C:\LanTask>`. If it does not, type this first:

```
cd C:\LanTask
```

### 5. Run the automatic tests (optional but recommended)

```
cd C:\LanTask
python test_v3.py
```

You should see numbered steps and then `ALL VERSION 3 TESTS PASSED!`. This test does not need the server to be running.

### 6. Start the server

```
cd C:\LanTask
python server.py
```

You should see `Server running on port 5000.` Leave this terminal open. If Windows shows a Firewall popup, click **Allow access** for private networks.

### 7. Start the client

Click the **+** button in the VS Code terminal panel to open a second terminal. A new terminal is a new session, so run `cd C:\LanTask` again before starting the client:

```
cd C:\LanTask
python client.py
```

To open more client windows, open another terminal each time and repeat both commands. Start the programs from the terminal instead of VS Code's Run button, so the right folder is always used.

## Quick Test on One Laptop

Open each terminal with `cd C:\LanTask` before running its command (server terminal: `python server.py`, each client terminal: `python client.py`).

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
cd C:\LanTask
$env:TASK_LEADER_PIN = "mypin"
python server.py
```

## Connecting Two Laptops Directly (No Wi-Fi, No Internet)

You only need one Ethernet cable between the two laptops. Most modern laptops detect the cable type automatically, so a normal cable works. A crossover cable is only needed for very old network cards.

Because there is no router to hand out addresses, we give each laptop its own fixed (static) IP address by hand. Both addresses must start with the same three numbers (`192.168.1`) and end with different numbers.

### Which IP goes where

| | Laptop 1 (Server and Leader) | Laptop 2 (Member) |
|---|---|---|
| Laptop IP address | `192.168.1.10` | `192.168.1.11` |
| Subnet mask | `255.255.255.0` | `255.255.255.0` |
| Default gateway | leave empty | leave empty |
| DNS | leave empty | leave empty |
| Files needed | `server.py`, `db.py`, `network_client.py`, `client.py` | `network_client.py`, `client.py` |
| Runs | `server.py` and `client.py` | `client.py` only |
| **Server IP to type inside the app** | `127.0.0.1` (or `192.168.1.10`) | **`192.168.1.10`** |

The most common mistake: on Laptop 2, the **Server IP** box in the app must be the **server's** address (`192.168.1.10`), not Laptop 2's own address (`192.168.1.11`).

Make sure each laptop has its files in `C:\LanTask` before you start. See **Which Files Go on Each Laptop** above.

> **Reminder:** on **both laptops**, run `cd C:\LanTask` in every terminal before `python server.py` or `python client.py`. The IP, ping, firewall, and `Test-NetConnection` commands do not need it.

### Step 1: Cable and Wi-Fi

1. Plug the Ethernet cable into both laptops. If a laptop has no Ethernet port, use a USB-to-Ethernet adapter.
2. Turn off Wi-Fi on both laptops (Settings > Network and internet > Wi-Fi > Off). Make sure the files are already on both laptops first.
3. Wait up to 30 seconds. In the next step, the Ethernet adapter should no longer say "Network cable unplugged". It may say **Unidentified network**, which is normal because there is no router.

### Step 2: Change the IP on Laptop 1 (the server)

**Option A: using the Windows menus (recommended for beginners)**

1. Press `Win + R`, type `ncpa.cpl`, and press Enter. The Network Connections window opens.
2. Right-click **Ethernet** and choose **Properties**. (Use the Ethernet adapter, not Wi-Fi. If it says "Network cable unplugged", check the cable.)
3. In the list, click **Internet Protocol Version 4 (TCP/IPv4)** and then click **Properties**.
4. Select **Use the following IP address** and type:
   - IP address: `192.168.1.10`
   - Subnet mask: `255.255.255.0` (Windows usually fills this in when you click the box)
   - Default gateway: leave empty
5. Leave the DNS boxes empty.
6. Click **OK**, then click **Close**.

**Option B: using a command (faster)**

Open PowerShell **as Administrator** (right-click PowerShell, then **Run as administrator**). First check your adapter name:

```
Get-NetAdapter
```

Look for the wired adapter, usually named `Ethernet`. If yours has a different name, such as `Ethernet 2`, use that name in the command below.

```
netsh interface ip set address name="Ethernet" static 192.168.1.10 255.255.255.0
```

**Check that it worked:**

```
ipconfig
```

Under the Ethernet adapter, you should see `IPv4 Address. . . : 192.168.1.10` and `Subnet Mask . . . : 255.255.255.0`.

### Step 3: Change the IP on Laptop 2 (the member)

Do exactly the same steps as Laptop 1, but use **`192.168.1.11`** as the IP address.

**Option A: using the Windows menus**

1. Press `Win + R`, type `ncpa.cpl`, and press Enter.
2. Right-click **Ethernet**, choose **Properties**, click **Internet Protocol Version 4 (TCP/IPv4)**, and click **Properties**.
3. Select **Use the following IP address** and type:
   - IP address: `192.168.1.11`
   - Subnet mask: `255.255.255.0`
   - Default gateway: leave empty
4. Leave the DNS boxes empty, click **OK**, then **Close**.

**Option B: using a command (PowerShell as Administrator)**

```
Get-NetAdapter
```

```
netsh interface ip set address name="Ethernet" static 192.168.1.11 255.255.255.0
```

**Check that it worked:**

```
ipconfig
```

You should see `IPv4 Address. . . : 192.168.1.11`.

### Step 4: Allow the app through Windows Firewall

Open PowerShell **as Administrator**.

On **Laptop 1** (the server), allow port 5000:

```
New-NetFirewallRule -DisplayName "LAN Task Monitor 5000" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow -RemoteAddress 192.168.1.0/24 -Profile Any
```

On **both laptops**, allow ping so you can test the cable:

```
New-NetFirewallRule -DisplayName "LAN Ping Allow" -Direction Inbound -Protocol ICMPv4 -IcmpType 8 -Action Allow -RemoteAddress 192.168.1.0/24 -Profile Any
```

### Step 5: Test with ping (before running the app)

On Laptop 2:

```
ping 192.168.1.10
```

On Laptop 1:

```
ping 192.168.1.11
```

You should see `Reply from ...` and `0% loss`. Do not continue until ping works in both directions.

### Step 6: Start the server and test the port

On Laptop 1:

```
cd C:\LanTask
python server.py
```

Leave this terminal open. On Laptop 2, check that the port is reachable:

```
Test-NetConnection 192.168.1.10 -Port 5000
```

You should see `TcpTestSucceeded : True`.

### Step 7: Set the Server IP in the app and start the clients

**Laptop 1 (Leader):** open a new terminal and run:

```
cd C:\LanTask
python client.py
```

On the login screen, keep Server IP as `127.0.0.1` (or type `192.168.1.10`), keep Port `5000`, choose **Group Leader / Admin**, and log in.

**Laptop 2 (Member):** open a terminal and run:

```
cd C:\LanTask
python client.py
```

On the login screen, change **Server IP** to `192.168.1.10` and keep Port `5000`. Choose **Member**, click **Find names** (after the leader has created a task), pick your name, and click **Log In**.

**Optional: pre-fill the server IP on Laptop 2.** So you do not have to type it every time, open `client.py` on Laptop 2 and find this line near the top:

```python
DEFAULT_HOST = "127.0.0.1"   # use 192.168.1.10 on Laptop 2
```

Change it to:

```python
DEFAULT_HOST = "192.168.1.10"   # use 192.168.1.10 on Laptop 2
```

Save the file (`Ctrl+S`) and start the client again. Only do this on Laptop 2. Leave Laptop 1 as it is.

### Step 8: Reconnecting after an error

If the cable is unplugged or the server stops, the app shows `Connection Failed! Please check your network connection or server availability.` Fix the problem, then click **Reconnect**. The app checks the server again and reloads the tasks and the chat. If you had to restart the server, remember to run `cd C:\LanTask` in its terminal before `python server.py`.

### Cleaning up after the demo

Put both Ethernet adapters back to automatic settings, turn Wi-Fi back on, and remove the firewall rules.

**Using the menus:** open `ncpa.cpl`, go to Ethernet > Properties > Internet Protocol Version 4 (TCP/IPv4) > Properties, and choose **Obtain an IP address automatically**.

**Or using commands (PowerShell as Administrator):**

```
netsh interface ip set address name="Ethernet" source=dhcp
netsh interface ip set dns name="Ethernet" source=dhcp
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
| 14 | Restart `server.py` (after `cd C:\LanTask`) | Tasks, notes, and chat history are still there |

## Troubleshooting

| Problem | What to try |
|---|---|
| `can't open file ... No such file or directory` | You forgot to change folders, or the file is missing. Run `cd C:\LanTask`, then check the file is there with `dir`. Compare it with the **Which Files Go on Each Laptop** table |
| `ModuleNotFoundError: No module named 'network_client'` or `'db'` | A required file is missing from `C:\LanTask`. Laptop 1 needs `db.py` and `network_client.py`, and Laptop 2 needs `network_client.py` |
| `unable to open database file` | Move the project to a simple folder like `C:\LanTask` (not Documents or OneDrive), then run `cd C:\LanTask` and start again |
| The app looks like an older version, or shows `'TaskClient' object has no attribute 'login'` | Some files are from an older version. Make sure `db.py`, `server.py`, `network_client.py`, and `client.py` are all the latest ones in `C:\LanTask`, and restart the server |
| `No module named 'tkinter'` | Re-run the Python installer, choose **Modify**, and tick **tcl/tk and IDLE** |
| `Could not start the server on port 5000` | Another `server.py` is already running. Close it first |
| `ipconfig` shows `Media disconnected` | The cable is not detected. Try another cable, another port, or a USB-to-Ethernet adapter |
| `ipconfig` shows an address starting with `169.254` | The static IP was not saved. Repeat Step 2 or Step 3 on that laptop |
| The `netsh` command says the interface name is wrong | Run `Get-NetAdapter` and use the exact adapter name (for example `Ethernet 2`) inside the quotes |
| Windows says there is an IP address conflict | Both laptops have the same IP. Laptop 1 must be `192.168.1.10` and Laptop 2 must be `192.168.1.11` |
| Ping says `Destination host unreachable` or times out | Check the cable, that Wi-Fi is off on both laptops, that the first three numbers match (`192.168.1`), that the subnet mask is `255.255.255.0`, and that the ping firewall rule exists |
| Ping works but `TcpTestSucceeded : False` | Start the server (after `cd C:\LanTask`), and check that the port 5000 firewall rule exists on Laptop 1 |
| Laptop 2 says Connection Failed but ping works | Check that the **Server IP** box says `192.168.1.10` (the server's address, not `192.168.1.11`) and the port is `5000` |
| Member sees no tasks | The member name must match **Assigned to**. Use **Find names** to pick it |

## Limitations

- Messages and the leader PIN are not encrypted. This is fine for an isolated classroom cable, but not for a real network.
- Members log in by name only, with no password.
- If two people edit the same task at the same time, the last save wins.
- The Messenger is one shared group chat. There are no private messages.
- The progress log shows the 10 most recent entries per task, but the database keeps all of them.
