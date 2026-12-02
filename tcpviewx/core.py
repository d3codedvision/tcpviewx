"""Socket collection, diffing, name resolution and connection closing."""
import functools
import ipaddress
import queue
import socket
import subprocess
import threading
from typing import NamedTuple

import psutil

HEADERS = ["Process", "PID", "Protocol", "State", "Local Address", "Local Port",
           "Remote Address", "Remote Port"]


class Row(NamedTuple):
    proto: str
    laddr: str
    lport: int
    raddr: str
    rport: int
    state: str
    pid: int  # 0 = unknown (another user's socket, without admin rights)
    process: str


def snapshot():
    names, rows = {}, []
    for c in psutil.net_connections("inet"):
        pid = c.pid or 0
        if pid and pid not in names:
            try:
                names[pid] = psutil.Process(pid).name()
            except psutil.Error:
                names[pid] = ""
        proto = "TCP" if c.type == socket.SOCK_STREAM else "UDP"
        if c.family == socket.AF_INET6:
            proto += "v6"
        rows.append(Row(
            proto,
            c.laddr.ip if c.laddr else "", c.laddr.port if c.laddr else 0,
            c.raddr.ip if c.raddr else "", c.raddr.port if c.raddr else 0,
            "" if c.status == psutil.CONN_NONE else c.status,
            pid, names.get(pid, "")))
    # known processes first
    rows.sort(key=lambda r: (not r.process, r.process.lower(), r.pid, r.proto, r.lport))
    return rows


def diff(prev, rows):
    """Return (state, [(key, row, tag)]); tag is "", "new", "changed" or "closed".

    prev is the state of the previous call, or None for the first one.
    """
    state, seen, out = {}, {}, []
    for r in rows:
        ident = (r.proto, r.laddr, r.lport, r.raddr, r.rport, r.pid)
        seen[ident] = n = seen.get(ident, 0) + 1  # shared ports repeat
        key = (*ident, n)
        state[key] = r
        if prev is None:
            tag = ""
        elif key not in prev:
            tag = "new"
        else:
            tag = "changed" if prev[key].state != r.state else ""
        out.append((key, r, tag))
    out += [(k, r, "closed") for k, r in (prev or {}).items() if k not in state]
    return state, out


def close_args(conn):
    """Validate [laddr, lport, raddr, rport] and build an ss filter for it.

    Runs in the root helper, so nothing unvalidated may reach ss.
    """
    laddr, lport, raddr, rport = conn
    ips = [str(ipaddress.ip_address(a)) for a in (laddr, raddr)]
    ports = [int(p) for p in (lport, rport)]
    if not all(0 < p < 65536 for p in ports):
        raise ValueError("port out of range")
    return ["src", f"[{ips[0]}]", "sport", "=", f":{ports[0]}",
            "dst", f"[{ips[1]}]", "dport", "=", f":{ports[1]}"]


def ss(args, kill=False):
    cmd = ["/usr/bin/ss", "-H", "-t", "-n", *(["-K"] if kill else []),
           "state", "established", *args]
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
    if done.returncode:
        raise OSError(done.stderr.strip() or "ss failed")
    return done.stdout


def close(conn):
    """Close one established TCP connection. Needs root."""
    if not ss(close_args(conn), kill=True).strip():
        raise OSError("connection was not closed (already gone, or no permission)")


@functools.lru_cache(maxsize=4096)
def service(port, proto):
    try:
        return socket.getservbyport(port, proto[:3].lower())
    except (OSError, OverflowError):
        return str(port)


def lookup(ip):
    try:
        return socket.gethostbyaddr(ip)[0]
    except (OSError, UnicodeError):
        return ip


class Resolver:
    """Reverse DNS in daemon threads: name() never blocks."""

    def __init__(self, workers=8):
        self.cache, self.todo = {}, queue.Queue()
        for _ in range(workers):
            threading.Thread(target=self._work, daemon=True).start()

    def _work(self):
        while True:
            ip = self.todo.get()
            self.cache[ip] = lookup(ip)

    def name(self, ip):
        if ip in ("", "0.0.0.0", "::"):
            return ip
        if ip not in self.cache:
            self.cache[ip] = ip
            self.todo.put(ip)
        return self.cache[ip]


def cells(row, name=None):
    """The eight display strings for a row; name maps ip -> host name."""
    def addr(ip, port):
        if not ip:
            return "*", "*"
        if name is None:
            return ip, str(port) if port else "*"
        return name(ip), service(port, row.proto) if port else "*"

    values = [row.process or "-", str(row.pid or "-"), row.proto, row.state,
              *addr(row.laddr, row.lport), *addr(row.raddr, row.rport)]
    # process and host names are chosen by others: no terminal escape sequences
    return ["".join(c if c.isprintable() else "?" for c in v) for v in values]


def csv_safe(values):
    """Stop spreadsheets from running cells as formulas ("-" alone is our blank)."""
    return ["'" + v if v != "-" and v.startswith(("=", "+", "-", "@")) else v
            for v in values]
