"""A minimal MCP client over stdio: start a server, call its tools. Standard library only."""
from __future__ import annotations

import json
import shlex
import subprocess


class McpClient:
    def __init__(self, command: str | list[str], name: str = "archivist"):
        cmd = shlex.split(command) if isinstance(command, str) else command
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True)
        self.next_id = 0
        self.info = self.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                                "clientInfo": {"name": name, "version": "2"}})
        self.notify("notifications/initialized")

    def request(self, method: str, params: dict | None = None) -> dict:
        self.next_id += 1
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.next_id, "method": method,
                                          "params": params or {}}) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("the MCP server closed the connection")
        reply = json.loads(line)
        if "error" in reply:
            raise RuntimeError(reply["error"].get("message"))
        return reply["result"]

    def notify(self, method: str) -> None:
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method}) + "\n")
        self.proc.stdin.flush()

    def call(self, tool: str, **args) -> dict:
        res = self.request("tools/call", {"name": tool, "arguments": args})
        if res.get("isError"):
            raise RuntimeError(res["content"][0]["text"] if res.get("content") else f"{tool} failed")
        return res["structuredContent"]

    def close(self) -> None:
        if self.proc.stdin:
            self.proc.stdin.close()
        self.proc.wait(timeout=5)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
