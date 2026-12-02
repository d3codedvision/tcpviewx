"""Run: python3 test_core.py"""
import socket
import sys

sys.path.insert(0, "tcpviewx")
import core
from core import Row, diff

a = Row("TCP", "10.0.0.1", 1000, "10.0.0.2", 443, "ESTABLISHED", 5, "x")
u = Row("UDP", "0.0.0.0", 5353, "", 0, "", 7, "y")

# first snapshot highlights nothing; identical sockets both survive
state, out = diff(None, [a, u, u])
assert [t for _, _, t in out] == ["", "", ""] and len(state) == 3

b = a._replace(state="CLOSE_WAIT")
c = a._replace(lport=1001)
state, out = diff(state, [b, c, u])
assert sorted(t for _, _, t in out) == ["", "changed", "closed", "new"]
# a closed row is shown once, then gone
state, out = diff(state, [b, c, u])
assert [t for _, _, t in out] == ["", "", ""]

assert core.close_args(["10.0.0.1", 1000, "10.0.0.2", 443])[0] == "src"
for bad in (["x; rm -rf /", 1, "1.1.1.1", 2], ["1.1.1.1", 0, "1.1.1.1", 2],
            ["1.1.1.1", "1 or", "1.1.1.1", 2], ["1.1.1.1", 1], None):
    try:
        core.close_args(bad)
    except (ValueError, TypeError):
        continue
    raise AssertionError(f"accepted {bad!r}")

# the ss filter must match exactly the one live connection (IPv4, IPv6, mapped)
for family, bind, target in ((socket.AF_INET, "127.0.0.1", "127.0.0.1"),
                             (socket.AF_INET6, "::1", "::1"),
                             (socket.AF_INET6, "::", "127.0.0.1")):
    srv = socket.socket(family)
    if bind == "::":
        srv.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
    srv.bind((bind, 0))
    srv.listen()
    cli = socket.create_connection((target, srv.getsockname()[1]))
    peer, _ = srv.accept()
    me, them = peer.getsockname(), peer.getpeername()
    found = core.ss(core.close_args([me[0], me[1], them[0], them[1]]))
    assert len(found.splitlines()) == 1, (bind, me, them, found)
    assert any(r.lport == me[1] and r.state == "ESTABLISHED" for r in core.snapshot())
    for s in (cli, peer, srv):
        s.close()

# hostile process and host names
bad = a._replace(process="=cmd\x1b[2J\r")
shown = core.cells(bad, lambda ip: "@evil\n")
assert shown[0] == "=cmd?[2J?" and shown[4] == "@evil?"
safe = core.csv_safe(shown + ["-", "+1", "-2"])
assert safe[0].startswith("'=") and safe[4] == "'@evil?"
assert safe[-3:] == ["-", "'+1", "'-2"]

print("ok")
