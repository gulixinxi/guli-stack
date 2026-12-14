#!/usr/bin/env python3
"""mcp_client.py — 最小 MCP 出站客户端（库形式，供 taskctl dispatch 调用）。

令牌只从环境变量 GULI_MCP_TOKEN 读取；不落盘、不回显；对外只暴露 token_fp。
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request

ENDPOINT = os.environ.get("GULI_MCP_ENDPOINT", "http://127.0.0.1:8797/mcp")
PROTOCOL_VERSION = "2025-06-18"


class McpError(RuntimeError):
    pass


def token() -> str:
    # GULI_MCP_TOKEN 直给；DSH 会给 Bot shell 注入 DSH_SECRET_GULI_MCP_TOKEN，作为兜底。
    t = (os.environ.get("GULI_MCP_TOKEN") or os.environ.get("DSH_SECRET_GULI_MCP_TOKEN") or "").strip()
    if not t:
        raise McpError("缺少环境变量 GULI_MCP_TOKEN（或 DSH_SECRET_GULI_MCP_TOKEN）")
    return t


def token_fp(tok: str | None = None) -> str:
    return hashlib.sha256((tok or token()).encode("utf-8")).hexdigest()[:16]


def call(method: str, params: dict | None = None, timeout: float = 70.0) -> tuple[int, dict, float]:
    payload = {"jsonrpc": "2.0", "id": int(time.time() * 1000) % 2_147_483_647, "method": method}
    if params is not None:
        payload["params"] = params
    req = urllib.request.Request(
        ENDPOINT, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json",
                 "Accept": "application/json, text/event-stream",
                 "Authorization": f"Bearer {token()}"},
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status, raw = resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        status, raw = exc.code, exc.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        raise McpError(f"连接失败: {exc}") from exc
    elapsed = round(time.time() - t0, 3)

    text = raw
    if text.startswith("event:") or "\ndata:" in text or text.startswith("data:"):
        lines = [ln[5:].strip() for ln in text.splitlines() if ln.startswith("data:")]
        text = lines[-1] if lines else text
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = {"_raw": text}
    if status == 401:
        raise McpError("401 Unauthorized：令牌无效或客户端已被删除")
    if isinstance(data, dict) and data.get("error"):
        raise McpError(f"MCP 错误: {data['error']}")
    return status, data, elapsed


def tool_text(name: str, arguments: dict, timeout: float = 70.0) -> tuple[dict, dict]:
    """调用工具并解析 content 文本；返回 (解析后的 payload, 原始响应)。"""
    status, data, _ = call("tools/call", {"name": name, "arguments": arguments}, timeout)
    content = ((data.get("result") or {}).get("content") or [])
    text = content[0].get("text", "") if content else ""
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        payload = {"_raw": text}
    return payload, {"http_status": status, "response": data, "text": text}
