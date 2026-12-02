#!/usr/bin/python3 -IB
"""Root helper, started with pkexec. One JSON request and reply per line."""
import json
import os
import sys

# -I drops the script directory from sys.path
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import core

for line in sys.stdin:
    try:
        msg = json.loads(line)
        if msg["cmd"] == "list":
            reply = {"rows": core.snapshot()}
        elif msg["cmd"] == "close":
            core.close(msg["conn"])
            reply = {}
        else:
            raise ValueError("unknown command")
    except Exception as e:  # report every failure to the GUI, keep serving
        reply = {"error": str(e)}
    print(json.dumps(reply), flush=True)
