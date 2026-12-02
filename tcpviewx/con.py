#!/usr/bin/python3
"""tcpvconx: command line socket list, like Sysinternals Tcpvcon."""
import argparse
import csv
import sys
from concurrent.futures import ThreadPoolExecutor

import core


def main():
    p = argparse.ArgumentParser(prog="tcpvconx", description="List TCP/UDP endpoints.")
    p.add_argument("-a", action="store_true",
                   help="all endpoints (default: established TCP)")
    p.add_argument("-c", action="store_true", help="CSV output")
    p.add_argument("-n", action="store_true", help="do not resolve addresses")
    p.add_argument("filter", nargs="?", help="process name or PID")
    args = p.parse_args()

    rows = core.snapshot()
    if not args.a:
        rows = [r for r in rows if r.state == "ESTABLISHED"]
    if args.filter:
        f = args.filter.lower()
        rows = [r for r in rows
                if (r.pid == int(f) if f.isdecimal() else f in r.process.lower())]
    name = None
    if not args.n:
        ips = list({ip for r in rows for ip in (r.laddr, r.raddr)
                    if ip not in ("", "0.0.0.0", "::")})
        with ThreadPoolExecutor(16) as pool:
            hosts = dict(zip(ips, pool.map(core.lookup, ips)))
        name = lambda ip: hosts.get(ip, ip)
    table = [core.HEADERS] + [core.cells(r, name) for r in rows]
    if args.c:
        csv.writer(sys.stdout, lineterminator="\n").writerows(map(core.csv_safe, table))
    else:
        widths = [max(map(len, col)) for col in zip(*table)]
        for line in table:
            print("  ".join(v.ljust(w) for v, w in zip(line, widths)).rstrip())


if __name__ == "__main__":
    try:
        main()
        sys.stdout.flush()
    except BrokenPipeError:  # piped into head
        sys.stderr.close()
