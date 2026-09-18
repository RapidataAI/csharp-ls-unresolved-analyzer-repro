#!/usr/bin/env python3
"""Send textDocument/implementation for IGreeter.Greet and report the answer.

    python3 probe.py <repo-root> <path-to-csharp-ls>
"""
import json, subprocess, sys, threading, queue, time
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
SERVER = sys.argv[2]
TARGET = ROOT / "src/MyApp/IGreeter.cs"
LINE, CHAR = 5, 12          # 1-indexed: `string Greet(string name);` -> the identifier

err = open(ROOT / "csharp-ls-stderr.log", "wb")
proc = subprocess.Popen([SERVER], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=err, cwd=str(ROOT))
q: queue.Queue = queue.Queue()

def reader():
    buf = b""
    while True:
        ch = proc.stdout.read(1)
        if not ch:
            break
        buf += ch
        if buf.endswith(b"\r\n\r\n"):
            n = int([l for l in buf.split(b"\r\n") if l.lower().startswith(b"content-length")][0].split(b":")[1])
            q.put(json.loads(proc.stdout.read(n)))
            buf = b""
threading.Thread(target=reader, daemon=True).start()

_id = 0
def send(method, params, notify=False):
    global _id
    m = {"jsonrpc": "2.0", "method": method, "params": params}
    if not notify:
        _id += 1
        m["id"] = _id
    b = json.dumps(m).encode()
    proc.stdin.write(f"Content-Length: {len(b)}\r\n\r\n".encode() + b)
    proc.stdin.flush()
    return _id

def wait(rid, timeout):
    end = time.time() + timeout
    while time.time() < end:
        try:
            m = q.get(timeout=1)
        except queue.Empty:
            continue
        if m.get("id") == rid and ("result" in m or "error" in m):
            return m
    return None

wait(send("initialize", {"processId": None, "rootUri": ROOT.as_uri(),
    "capabilities": {"textDocument": {"implementation": {"dynamicRegistration": False}}}}), 300)
send("initialized", {}, notify=True)
time.sleep(30)

m = wait(send("textDocument/implementation",
    {"textDocument": {"uri": TARGET.as_uri()},
     "position": {"line": LINE - 1, "character": CHAR - 1}}), 60)

if m is None:
    print("NO RESPONSE")
elif "error" in m:
    print(f"ERROR  {json.dumps(m['error'])}")
else:
    print(f"OK     {len(m.get('result') or [])} implementation(s)")

proc.terminate()
err.close()
