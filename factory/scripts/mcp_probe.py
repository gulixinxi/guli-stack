#!/usr/bin/env python3
"""mcp_probe.py — 谷粒侧 MCP 出站客户端（带证据落盘）。

用途：对 ds-bot 的入站 MCP（默认 http://127.0.0.1:8797/mcp）发起标准 JSON-RPC 调用，
      并把每次请求/响应原样存进 evidence/<TEST_ID>/<step>/。

安全约束：
- 令牌只从环境变量 GULI_MCP_TOKEN 读取，不落盘、不回显、不写进证据文件；
- 证据里只存 token_fp（sha256 前 16 位）。

用法：
  set GULI_MCP_TOKEN=...          (cmd)   |  $env:GULI_MCP_TOKEN="..."  (pwsh)
  python -B scripts/mcp_probe.py --test-id MCP-T01 init
  python -B scripts/mcp_probe.py --test-id MCP-T02 tools
  python -B scripts/mcp_probe.py --test-id MCP-T03 call --tool list_groups --args '{}'
  python -B scripts/mcp_probe.py --test-id MCP-T06 e2e --group "GULI-PILOT-001 隔离试点" --text "..." --wait 25
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "evidence"
ENDPOINT = os.environ.get("GULI_MCP_ENDPOINT", "http://127.0.0.1:8797/mcp")


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def token() -> str:
    # GULI_MCP_TOKEN 直给；DSH 给 Bot shell 注入的是 DSH_SECRET_GULI_MCP_TOKEN，兜底取它。
    t = (os.environ.get("GULI_MCP_TOKEN") or os.environ.get("DSH_SECRET_GULI_MCP_TOKEN") or "").strip()
    if not t:
        raise SystemExit("[ERR] 缺少环境变量 GULI_MCP_TOKEN（或 DSH_SECRET_GULI_MCP_TOKEN）")
    return t


def token_fp(t: str) -> str:
    return hashlib.sha256(t.encode("utf-8")).hexdigest()[:16]


class Probe:
    def __init__(self, test_id: str, endpoint: str = ENDPOINT, verbose: bool = True):
        self.test_id = test_id
        self.endpoint = endpoint
        self.verbose = verbose
        self.tok = token()
        self.fp = token_fp(self.tok)
        self._id = 0
        self.base = EVIDENCE / test_id
        self.base.mkdir(parents=True, exist_ok=True)
        self.steps: list[str] = []

    def rpc(self, method: str, params: dict | None = None, step: str | None = None,
            timeout: float = 70.0) -> dict:
        self._id += 1
        payload = {"jsonrpc": "2.0", "id": self._id, "method": method}
        if params is not None:
            payload["params"] = params
        step = step or method.replace("/", "_")
        d = self.base / f"{len(self.steps)+1:02d}_{step}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "request.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.endpoint, data=body, method="POST",
            headers={"Content-Type": "application/json",
                     "Accept": "application/json, text/event-stream",
                     "Authorization": f"Bearer {self.tok}"},
        )
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = resp.status
                raw = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            status = exc.code
            raw = exc.read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001
            status = 0
            raw = f"CONNECTION_ERROR: {exc}"
        elapsed = round(time.time() - t0, 3)

        text = raw
        if text.startswith("event:") or "\ndata:" in text or text.startswith("data:"):
            lines = [ln[5:].strip() for ln in text.splitlines() if ln.startswith("data:")]
            text = lines[-1] if lines else text
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = {"_raw": text}

        (d / "response.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        meta = {
            "test_id": self.test_id, "step": step, "endpoint": self.endpoint,
            "http_status": status, "elapsed_s": elapsed, "rpc_id": self._id,
            "token_fp": self.fp, "at": now(),
        }
        (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        self.steps.append(step)

        if self.verbose:
            summary = "error" if (isinstance(data, dict) and data.get("error")) else "ok"
            print(f"[{status}] {method} -> {summary} ({elapsed}s)  -> {d.name}")
            if isinstance(data, dict) and data.get("error"):
                print(f"        error: {data['error']}")
        return data


def summarize(payload: dict, keys: list[str]) -> None:
    """只打印少量字段，避免把大段聊天内容刷屏。"""
    result = payload.get("result", {})
    if isinstance(result, dict):
        for k in keys:
            if k in result:
                v = result[k]
                if isinstance(v, list):
                    print(f"        {k}: {len(v)} 项")
                else:
                    print(f"        {k}: {v}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test-id", required=True)
    ap.add_argument("--endpoint", default=ENDPOINT)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init")
    sub.add_parser("tools")

    c = sub.add_parser("call")
    c.add_argument("--tool", required=True)
    c.add_argument("--args", default="{}")

    e = sub.add_parser("e2e")
    e.add_argument("--group", required=True)
    e.add_argument("--text", required=True)
    e.add_argument("--wait", type=int, default=25)
    e.add_argument("--read-only", action="store_true", help="不发消息，只读历史")

    a = ap.parse_args()
    p = Probe(a.test_id, a.endpoint)

    if a.cmd == "init":
        r = p.rpc("initialize", {"protocolVersion": "2025-06-18",
                                 "capabilities": {}, "clientInfo": {"name": "guli-factory", "version": "0.1"}},
                  "initialize")
        summarize(r, ["protocolVersion", "serverInfo", "capabilities"])
        return 0 if "result" in r else 1

    if a.cmd == "tools":
        r = p.rpc("tools/list", {}, "tools_list")
        tools = (r.get("result") or {}).get("tools") or []
        print(f"        tools: {len(tools)} 个 -> {[t.get('name') for t in tools]}")
        return 0 if tools else 1

    if a.cmd == "call":
        args = json.loads(a.args)
        r = p.rpc("tools/call", {"name": a.tool, "arguments": args}, f"call_{a.tool}")
        if "error" in r:
            return 1
        result = r.get("result", {})
        content = result.get("content") if isinstance(result, dict) else None
        if isinstance(content, list):
            for item in content[:3]:
                text = item.get("text", "")
                print(f"        -> {text[:300]}")
        elif isinstance(result, dict):
            print("        result keys:", list(result.keys()))
        return 0

    if a.cmd == "e2e":
        group = a.group
        since = int(time.time() * 1000)
        if a.read_only:
            r = p.rpc("tools/call", {"name": "read_chat", "arguments": {"group": group}}, "read_chat")
        else:
            r = p.rpc("tools/call", {"name": "send_to_group", "arguments": {"group": group, "text": a.text}},
                      "send_to_group")
            after = int(time.time() * 1000)
            for item in ((r.get("result") or {}).get("content") or []):
                try:
                    after = int(json.loads(item.get("text", "")).get("after", after))
                except Exception:  # noqa: BLE001
                    pass
            since = after
            w = p.rpc("tools/call", {"name": "wait_for_reply",
                                     "arguments": {"group": group, "after": after, "timeoutSeconds": a.wait}},
                      "wait_for_reply")
            rd = p.rpc("tools/call", {"name": "read_chat", "arguments": {"group": group}}, "read_chat_after")
            done = None
            for item in ((w.get("result") or {}).get("content") or []):
                try:
                    done = json.loads(item.get("text", "")).get("done")
                except Exception:  # noqa: BLE001
                    pass
            print(f"        wait done={done}")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
