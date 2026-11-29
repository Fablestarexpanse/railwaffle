import json
import os
import subprocess
import sys

from railwaffle import rpc


def exchange(root, allow_writes=False):
    command = [sys.executable, "-m", "railwaffle.cli", "mcp"]
    if allow_writes:
        command.append("--allow-catalog-writes")
    messages = [
        {"id": 1, "method": "tools/list"},
        {"id": 2, "method": "initialize",
         "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                    "clientInfo": {"name": "test", "version": "1"}}},
        {"method": "notifications/initialized"},
        {"id": 3, "method": "tools/list"},
        {"id": 4, "method": "tools/call", "params": {"name": "rw.scale.list"}},
        {"id": 5, "method": "tools/call",
         "params": {"name": "rw.scale.list", "arguments": {"unexpected": 1}}},
        {"id": 6, "method": "tools/call",
         "params": {"name": "rw.cad.solidcraft_to_step",
                    "arguments": {"design_path": str(root.parent / "outside.sc"), "out_dir": str(root)}}},
        {"id": 7, "method": "tools/call",
         "params": {"name": "rw.cad.solidcraft_to_step",
                    "arguments": {"design_path": str(root / "missing.sc"), "out_dir": str(root)}}},
        {"id": 8, "method": "tools/call",
         "params": {"name": "rw.catalog.set_production", "arguments": {}}},
    ]
    payload = "".join(json.dumps(dict(jsonrpc="2.0", **message)) + "\n" for message in messages)
    output = subprocess.run(command, input=payload, check=True, capture_output=True, text=True,
                            env=dict(os.environ, RW_PROJECT_ROOT=str(root)), timeout=30)
    return [json.loads(line) for line in output.stdout.splitlines()]


def test_mcp_uses_shared_operations_and_guards_paths(tmp_path):
    early, initialized, listing, scales, bad_args, outside, missing, denied = exchange(tmp_path)
    assert early["error"]["code"] == -32002
    assert initialized["result"]["protocolVersion"] == "2025-11-25"
    names = {tool["name"] for tool in listing["result"]["tools"]}
    assert "rw.cad.import_return" not in names
    assert "rw.catalog.set_production" not in names
    assert "rw.cad.solidcraft_to_native" in names
    expected = rpc.handle({"id": "test", "method": "scale.list"})["result"]
    assert scales["result"]["structuredContent"] == {"result": expected}
    assert bad_args["result"]["isError"]
    assert json.loads(outside["result"]["content"][0]["text"])["error"]["code"] == "forbidden"
    assert json.loads(missing["result"]["content"][0]["text"])["error"]["code"] == "invalid_params"
    assert denied["error"]["code"] == -32602


def test_mcp_can_enable_reviewed_return_without_enabling_production(tmp_path):
    names = {tool["name"] for tool in exchange(tmp_path, True)[2]["result"]["tools"]}
    assert "rw.cad.import_return" in names
    assert "rw.catalog.set_production" not in names
