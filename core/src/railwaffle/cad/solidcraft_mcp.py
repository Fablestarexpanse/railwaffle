"""Local file transfer with the optional SolidCraft MCP server."""

import json
import shutil
import subprocess
from contextlib import contextmanager
from pathlib import Path
from queue import Empty, Queue
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic
from uuid import uuid4

from jsonschema import SchemaError, ValidationError, validate

from railwaffle.cad import solidcraft
from railwaffle.mcp import VERSIONS

_FAIL = solidcraft.SolidCraftUnavailable


class Session:
    def __init__(self, process):
        self.process = process
        self.lines = Queue()
        self.sequence = 0
        Thread(target=self._read, daemon=True).start()
        negotiated = self.request("initialize", protocolVersion=VERSIONS[0], capabilities={},
                                  clientInfo={"name": "RailWaffle", "version": "0.1.0"})
        self.version = negotiated.get("protocolVersion")
        capabilities = negotiated.get("capabilities")
        if (self.version not in VERSIONS or not isinstance(capabilities, dict)
                or not isinstance(capabilities.get("tools"), dict)):
            raise _FAIL("SolidCraft did not negotiate a supported MCP tools protocol")
        server = negotiated.get("serverInfo")
        self.server = server if isinstance(server, dict) else {}
        self._send({"method": "notifications/initialized"})
        self.schemas = {}
        cursor = None
        for _ in range(10):
            page = self.request("tools/list", **({"cursor": cursor} if cursor else {}))
            tools = page.get("tools")
            if not isinstance(tools, list):
                raise _FAIL("SolidCraft omitted its MCP tool list")
            for tool in tools:
                if (isinstance(tool, dict) and isinstance(tool.get("name"), str)
                        and isinstance(tool.get("inputSchema"), dict)):
                    self.schemas[tool["name"]] = tool["inputSchema"]
            cursor = page.get("nextCursor")
            if not cursor:
                break
        else:
            raise _FAIL("SolidCraft MCP tool list did not finish")

    def _read(self):
        try:
            for line in self.process.stdout:
                self.lines.put(line)
        finally:
            self.lines.put(None)

    def _send(self, message):
        try:
            self.process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}, allow_nan=False) + "\n")
            self.process.stdin.flush()
        except OSError as error:
            raise _FAIL("SolidCraft closed its MCP input") from error

    def request(self, method, *, timeout=20, **params):
        self.sequence += 1
        self._send({"id": self.sequence, "method": method, "params": params})
        deadline = monotonic() + timeout
        while monotonic() < deadline:
            try:
                line = self.lines.get(timeout=max(0, deadline - monotonic()))
            except Empty:
                break
            if line is None:
                raise _FAIL("SolidCraft closed its MCP output")
            try:
                response = json.loads(line)
            except ValueError as error:
                raise _FAIL("SolidCraft sent invalid MCP JSON") from error
            if not isinstance(response, dict) or response.get("jsonrpc") != "2.0":
                raise _FAIL("SolidCraft sent an invalid MCP message")
            if response.get("id") != self.sequence:
                continue
            result = response.get("result")
            if isinstance(result, dict):
                return result
            raise _FAIL(f"SolidCraft refused {method}: {response.get('error')}")
        raise _FAIL(f"SolidCraft {method} timed out")

    def call(self, name, **arguments):
        schema = self.schemas.get(name)
        if schema is None:
            raise _FAIL(f"SolidCraft does not advertise the {name} tool")
        try:
            validate(arguments, schema)
        except (ValidationError, SchemaError) as error:
            raise _FAIL(f"SolidCraft {name} schema rejected the transfer: {error.message}") from error
        result = self.request("tools/call", timeout=120, name=name, arguments=arguments)
        if result.get("isError"):
            raise _FAIL(f"SolidCraft {name} failed: {result.get('content')}")
        payload = result.get("structuredContent")
        if payload is None:
            try:
                payload = json.loads(result["content"][0]["text"])
            except (KeyError, IndexError, TypeError, ValueError) as error:
                raise _FAIL(f"SolidCraft {name} returned an unreadable result") from error
        if not isinstance(payload, dict) or payload.get("ok") is False:
            raise _FAIL(f"SolidCraft {name} did not complete")
        return payload


@contextmanager
def connect(executable: Path, folder: Path):
    args = [str(executable), "mcp", "--headless", "--allow-path", str(folder),
            "--require-allow-path", "--compact"]
    try:
        process = subprocess.Popen(args, cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
    except OSError as error:
        raise _FAIL(f"could not start SolidCraft MCP: {error.strerror or error}") from error
    with process:
        try:
            yield Session(process)
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def transfer(source: Path, destination: Path, *, to_native: bool) -> dict:
    executable = solidcraft.discover()
    if executable is None:
        raise _FAIL("SolidCraft is unavailable; set SOLIDCRAFT_CLI or add solidcraft-cli to PATH")
    destination.mkdir(parents=True, exist_ok=True)
    suffix = ".sc" if to_native else ".step"
    with TemporaryDirectory(prefix=".solidcraft-", dir=destination) as temporary:
        stage = Path(temporary)
        staged_source = stage / f"source{source.suffix.lower()}"
        staged_result = stage / f"result{suffix}"
        shutil.copyfile(source, staged_source)
        with connect(executable, stage) as session:
            if to_native:
                session.call("open", path=str(staged_source), up="z")
                session.call("save", path=str(staged_result), format="container")
                session.call("open", path=str(staged_result))
            else:
                session.call("open", path=str(staged_source))
                session.call("export", path=str(staged_result), format="step")
            if not staged_result.is_file() or not staged_result.stat().st_size:
                raise _FAIL("SolidCraft did not create a transfer file")
            bodies = session.call("measure", summary=True).get("bodies")
            if (not isinstance(bodies, list) or len(bodies) != 1 or not isinstance(bodies[0], dict)
                    or bodies[0].get("closed") is not True):
                raise _FAIL("SolidCraft transfer requires exactly one closed solid")
        if not to_native:
            solidcraft.measure_step(executable, staged_result)
        output = destination / f"solidcraft-{uuid4().hex}{suffix}"
        staged_result.rename(output)
    return {"path": str(output), "protocol_version": session.version,
            "solidcraft_version": session.server.get("version"), "body_count": 1, "closed": True}
