"""Run Jarvis as an MCP (Model Context Protocol) stdio server, merged from Clicker.

Other agents such as Claude Code, Codex or Cursor can start it with:
    python mcp_server.py
and then list and call Jarvis's own tools over MCP. Jarvis's ask-first safety
still applies inside its tools: anything a tool would normally confirm (running
commands, sending, deleting, merging) still goes through that tool's own checks,
and with nobody at this console those approvals are declined.
"""

import inspect
import json
import sys


def _tool_list():
    import tools as jarvis_tools
    result = []
    for name, fn in sorted(jarvis_tools.TOOLS.items()):
        if not callable(fn):
            continue
        properties = {}
        try:
            for param in inspect.signature(fn).parameters.values():
                if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
                    continue
                properties[param.name] = {"type": "string"}
        except (TypeError, ValueError):
            properties = {}
        result.append({
            "name": name,
            "description": (fn.__doc__ or "").strip().splitlines()[0] if (fn.__doc__ or "").strip() else name,
            "inputSchema": {"type": "object", "properties": properties},
        })
    return result


def _handle(message):
    method = message.get("method")
    rid = message.get("id")
    params = message.get("params") if isinstance(message.get("params"), dict) else {}
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": params.get("protocolVersion") or "2025-06-18",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "Jarvis", "version": "1.5.0"},
        }}
    if method in ("notifications/initialized", "initialized"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": _tool_list()}}
    if method == "tools/call":
        name = str(params.get("name") or "").strip()
        args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        if not name:
            return {"jsonrpc": "2.0", "id": rid, "result": {
                "content": [{"type": "text", "text": "No tool name was given."}], "isError": True}}
        import tools as jarvis_tools
        try:
            text = jarvis_tools.run_tool(name, args)
        except Exception as exc:
            text = "Tool %s failed: %s" % (name, exc)
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "content": [{"type": "text", "text": str(text)}], "isError": False}}
    if rid is not None:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Unknown method: %s" % method}}
    return None


def serve(stdin=None, stdout=None):
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if not isinstance(message, dict):
            continue
        response = _handle(message)
        if response is not None:
            stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            stdout.flush()
    return 0


def main():
    return serve()


if __name__ == "__main__":
    raise SystemExit(main())
