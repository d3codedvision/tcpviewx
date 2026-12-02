# tcpviewx

tcpviewx shows every TCP and UDP endpoint on your Linux machine, and the process that owns it, in a live table. It is modelled on [Microsoft's Sysinternals TCPView for Windows](https://learn.microsoft.com/en-us/sysinternals/downloads/tcpview), written from scratch for Linux. It is not affiliated with or endorsed by Microsoft.

![The tcpviewx window listing connections of a python3 process. New rows are green, changed rows yellow and the closed row red, and a Change column says the same in words.](docs/screenshot.png)

## Features

- Live list of TCP, TCPv6, UDP and UDPv6 endpoints with process name, PID, state, addresses and ports.
- Change highlighting on each refresh: **New** (green), **Changed** state (yellow) and **Closed** (red, shown for one refresh). The Change column names each one, so you do not depend on color.
- Sortable and resizable columns.
- Refresh every 1, 2 or 5 seconds, or pause.
- Switch between host and service names (such as `localhost` and `postgresql`) and plain numbers.
- Close established TCP connections.
- Save the table as CSV.
- Optional admin mode that also shows the processes of other users.
- `tcpvconx`, a command line version.

## Requirements

A Debian-based distribution with `apt`, for example Ubuntu 24.04 or Zorin OS 18. Tested on Zorin OS 18.1 with GNOME on Wayland.

`apt` installs the dependencies: Python 3.10 or newer, PyGObject, GTK 3, psutil, iproute2 and pkexec.

## Install

Download the `.deb` file from the [latest release](https://github.com/d3codedvision/tcpviewx/releases/latest). Then, in the folder where you saved it, run:

```bash
sudo apt install ./tcpviewx_*_all.deb
```

To remove it:

```bash
sudo apt remove tcpviewx
```

## Using the window

Open **tcpviewx** from the applications menu, or run:

```bash
tcpviewx
```

| Control | What it does | Keyboard |
|---|---|---|
| Resolve names | Shows host and service names instead of numbers | Alt+R |
| All processes (admin) | Asks for your password and shows the processes of all users | Alt+P |
| Refresh | Sets the refresh rate, or pauses | Alt+F |
| Save CSV | Writes the table to a file | Alt+S |
| Close connection | Closes the selected established TCP connections, after you confirm | Alt+C, or the right-click menu (Shift+F10) |

Click a column title to sort. Until you sort, new rows appear at the top. Select several rows with Ctrl or Shift.

The bar at the bottom counts endpoints, established and listening sockets, and sockets whose process is unknown.

## Using the command line

```bash
tcpvconx [-a] [-c] [-n] [process name or PID]
```

| Option | Meaning |
|---|---|
| `-a` | All endpoints. Without it, only established TCP connections |
| `-c` | CSV output |
| `-n` | Do not resolve names |
| `process name or PID` | Show only matches. A name matches any part of the process name |

Examples:

```bash
tcpvconx -a -n
```

```bash
tcpvconx -a firefox
```

```bash
sudo tcpvconx -a -c > connections.csv
```

## Admin rights

Without them, Linux does not say which process owns another user's socket. Those rows show `-` as process and PID.

- In the window, tick **All processes (admin)**. Closing a connection also asks for your password.
- On the command line, use `sudo tcpvconx`.

The window itself never runs as root. A small helper (`/usr/lib/tcpviewx/helper.py`) is started with `pkexec`. It can only do two things: list sockets, and close one established TCP connection whose addresses and ports it has validated. It exits when you close the window.

## Limitations

- Closing connections needs a kernel built with `CONFIG_INET_DIAG_DESTROY`. The Zorin OS 18.1 kernel used for testing has it.
- Only established TCP connections can be closed.
- It shows endpoints, not traffic: there is no packet capture, byte count or history.
- The interface is in English.

## Build from source

```bash
git clone https://github.com/d3codedvision/tcpviewx.git
```

```bash
cd tcpviewx
```

```bash
./build-deb.sh
```

The package is written to `dist/`. You can also run it without installing, if `python3-gi`, `gir1.2-gtk-3.0` and `python3-psutil` are present:

```bash
./tcpviewx/gui.py
```

Run the test:

```bash
python3 test_core.py
```

## Project layout

| Path | Contents |
|---|---|
| `tcpviewx/core.py` | Socket collection, change detection, name resolution, closing |
| `tcpviewx/gui.py` | GTK window |
| `tcpviewx/con.py` | `tcpvconx` command line tool |
| `tcpviewx/helper.py` | Root helper used through `pkexec` |
| `data/` | Menu entry and icon |
| `build-deb.sh` | Builds the Debian package |

## License

tcpviewx is free software under the [GNU General Public License, version 3](LICENSE).
