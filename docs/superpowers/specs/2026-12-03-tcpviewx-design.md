# tcpviewx design

## Intent

A Linux clone of Sysinternals TCPView, shipped as a `.deb`. Written from scratch; no Microsoft code or assets.

## Goals

- Live table of all TCP/UDP endpoints with process name and PID, sortable, refreshed every second.
- Row colors: green for new, yellow for state change, red for closed.
- Toggle between resolved names and numeric addresses. Save to CSV.
- Command line mode like `tcpvcon`: `-a`, `-c`, `-n`, optional process name or PID.
- With `pkexec`: show all processes and close established TCP connections.

## Non-goals

Packet capture, firewalling, history, Windows services.

## Constraints

Zorin OS 18 (Ubuntu 24.04 base), GNOME on Wayland. Dependencies from apt only. Unprivileged, other users' sockets have no process (247 of 374 on this machine).

## Approaches

- **Python + GTK3 + psutil (chosen):** small, native on GNOME, apt dependencies.
- **C++/Qt:** faster, much more code.
- **Terminal UI:** simple, but not like TCPView.

## Decisions

- The GUI never runs as root. A helper started with `pkexec` returns snapshots and closes connections (`ss -K`).
- Package `tcpviewx`, version 1.0, `Architecture: all`.
- Not installed on this machine without asking.
