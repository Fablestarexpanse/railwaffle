"""Start `solidcraft-cli mcp --headless` (stdio), negotiate a protocol version and list tools. Prints JSON.

Find the CLI using SOLIDCRAFT_CLI or PATH.
Home-directory prefixes are scrubbed from the output so it is safe to paste into committed docs.
"""
import json
import re
import subprocess
import sys
import threading

from railwaffle.cad.solidcraft import discover

VERSIONS = ["2026-07-28", "2025-11-25", "2025-06-18"]
_HOME = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"']+", re.IGNORECASE)


def scrub(text):
    return _HOME.sub("<home>", text)


def rpc(proc, msg, expect_reply=True, timeout=20):
    proc.stdin.write(json.dumps(msg) + "\n")
    proc.stdin.flush()
    if not expect_reply:
        return None
    out = {}

    def read():
        while True:
            line = proc.stdout.readline()
            if not line:
                return
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if obj.get("id") == msg["id"]:
                out["r"] = obj
                return

    t = threading.Thread(target=read, daemon=True)
    t.start()
    t.join(timeout)
    return out.get("r", {"timeout": True})


def main():
    cli = discover()
    if cli is None:
        raise SystemExit("Set SOLIDCRAFT_CLI or add solidcraft-cli to PATH.")
    report = {"cli": str(cli), "attempts": []}
    for v in VERSIONS:
        proc = subprocess.Popen([str(cli), "mcp", "--headless"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, encoding="utf-8")
        init = rpc(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                          "params": {"protocolVersion": v, "capabilities": {},
                                     "clientInfo": {"name": "railwaffle-probe", "version": "0.1.0"}}})
        attempt = {"requested": v, "initialize": init}
        if "result" in init:
            rpc(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"}, expect_reply=False)
            tools = rpc(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
            attempt["tool_names"] = [t["name"] for t in tools.get("result", {}).get("tools", [])]
            if "result" not in tools:
                attempt["tools_list_raw"] = tools
        proc.kill()
        attempt["stderr_head"] = proc.stderr.read()[:1500]
        report["attempts"].append(attempt)
        if "result" in init:
            break
    sys.stdout.write(scrub(json.dumps(report, indent=2)))


if __name__ == "__main__":
    main()
