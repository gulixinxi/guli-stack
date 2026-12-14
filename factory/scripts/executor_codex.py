#!/usr/bin/env python3
"""executor_codex.py — Codex 订阅执行器（走本机 codex CLI 的 ChatGPT 登录态，按订阅额度，不烧 API token 费）。

与 executor_minimax.py / executor_deepseek.py 同一契约：读 request.json → 调模型 → 写 result.json（source=executor-emitted）。

调用链：python scripts/executor_codex.py → `codex exec -m <model> -s read-only --ephemeral -o last.txt -`
（登录态来自 ~/.codex/auth.json，即 ChatGPT 订阅；不需要 API key，也不读 DSH 的插件进程）。

可调环境变量：
  GULI_CODEX_MODEL     默认 gpt-6.2-sol
  GULI_CODEX_EFFORT    默认 high（low/medium/high/xhigh）
  GULI_CODEX_TIMEOUT   默认 900 秒
  GULI_CODEX_BIN       默认 codex（PATH 里的 npm 全局包装）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_identity import collect  # noqa: E402

MODEL = os.environ.get("GULI_CODEX_MODEL", "gpt-6.2-sol")
EFFORT = os.environ.get("GULI_CODEX_EFFORT", "high")
TIMEOUT = int(os.environ.get("GULI_CODEX_TIMEOUT", "900"))
CODEX_BIN = os.environ.get("GULI_CODEX_BIN", "codex")
AUTH = Path.home() / ".codex" / "auth.json"


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def codex_path() -> str:
    found = shutil.which(CODEX_BIN)
    if not found:
        raise RuntimeError(f"找不到 codex CLI（PATH 里没有 {CODEX_BIN}）")
    if not AUTH.is_file():
        raise RuntimeError("找不到 ~/.codex/auth.json：codex CLI 未登录 ChatGPT 订阅")
    return found


def required_fields(task: dict) -> tuple[list[str], list[str]]:
    keys, pinned = [], []
    for spec in (task.get("checks") or []):
        if spec.get("type") == "json_has_keys":
            keys += spec.get("keys", [])
        elif spec.get("type") == "json_equals" and "field" in spec:
            field = spec["field"]
            if field not in keys:
                keys.append(field)
            pinned.append(f"{field} 必须等于 {json.dumps(spec.get('value'), ensure_ascii=False)}")
    return keys, pinned


def build_prompt(task: dict, inputs: list[Path]) -> str:
    keys, pinned = required_fields(task)
    key_list = "、".join(keys) if keys else "task_id"
    body = []
    for p in inputs:
        text = p.read_text(encoding="utf-8", errors="replace")
        body.append(f"[{p.name}]\n{text.rstrip()}")
    lines = [
        f"【工单】{task['task_id']} / {task['attempt_id']}",
        f"任务：{task['title']}",
        "验收标准：",
        *[f"- {c}" for c in (task.get("acceptance_criteria") or [])],
        "数据（内联，勿读其他文件、勿访问网络、勿调用任何工具）：",
        *body,
        "输出要求：",
        "1) 只输出一个 JSON 对象，不要代码块标记，不要解释，不要寒暄。",
        f"2) JSON 必须包含字段：{key_list}。",
        *([f"3) {p}" for p in pinned] if pinned else []),
        "4) 数值必须从数据真实计算，保留两位小数；算不出来就写 null，不要编造。",
    ]
    return "\n".join(lines)


def call_codex(prompt: str, workdir: Path) -> tuple[str, str, float]:
    binp = codex_path()
    last = workdir / "codex_last_message.txt"
    cmd = [
        binp, "exec",
        "-m", MODEL,
        "-s", "read-only",
        "--skip-git-repo-check",
        "--ephemeral",
        "--ignore-user-config",
        "-c", "project_doc_max_bytes=0",
        "-c", f'model_reasoning_effort="{EFFORT}"',
        "-o", str(last),
        "-",
    ]
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                              encoding="utf-8", cwd=str(workdir), timeout=TIMEOUT)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"codex exec 超时（{TIMEOUT}s）") from exc
    elapsed = round(time.time() - t0, 3)
    stderr = (proc.stderr or "").strip()
    (workdir / "codex_stderr.txt").write_text(stderr, encoding="utf-8")
    if proc.returncode != 0:
        raise RuntimeError(f"codex exec 退出码 {proc.returncode}: {stderr[-300:]}")
    if not last.is_file() or not last.read_text(encoding="utf-8").strip():
        raise RuntimeError(f"codex 未产出最后一轮消息（stderr 末段：{stderr[-200:]})")
    return last.read_text(encoding="utf-8"), stderr, elapsed


def parse_json(text: str) -> dict:
    t = text.strip()
    t = re.sub(r"^```[a-zA-Z0-9]*\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", t, re.S)
        if not m:
            raise ValueError(f"回执不是 JSON: {t[:120]!r}")
        return json.loads(m.group(0))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task-file", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--executor", default="codex")
    args = ap.parse_args()

    workdir, outdir = Path(args.workdir).resolve(), Path(args.outdir).resolve()
    task = json.loads(Path(args.task_file).read_text(encoding="utf-8"))
    inputs = [Path(p) for p in task["input_files"]]
    started = now()
    result = {
        "task_id": task["task_id"], "attempt_id": task["attempt_id"],
        "executor": "codex", "exit_code": 0, "started_at": started, "finished_at": None,
        "outputs": [], "source": "executor-emitted",
        "observed_identity": collect("codex"),
        "claimed_identity": {"agent": task.get("assigned_agent"), "model": MODEL,
                             "channel": "codex-cli-chatgpt-subscription", "declared_executor": args.executor},
        "stdout_sha256": None, "stderr_sha256": None,
    }

    try:
        for p in inputs:
            expect = (task.get("input_hashes") or {}).get(p.name)
            if expect and sha256_file(p) != expect:
                raise ValueError(f"输入哈希不符: {p.name}")

        prompt = build_prompt(task, inputs)
        (workdir / "prompt.txt").write_text(prompt, encoding="utf-8")
        text, stderr, elapsed = call_codex(prompt, workdir)
        (workdir / "raw_reply.txt").write_text(text, encoding="utf-8")

        payload = parse_json(text)
        payload.setdefault("task_id", task["task_id"])
        out = workdir / "result_from_executor.json"
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

        ver = subprocess.run([codex_path(), "--version"], capture_output=True,
                             text=True, timeout=30).stdout.strip()
        result["stderr_sha256"] = sha256_file(workdir / "codex_stderr.txt") if (workdir / "codex_stderr.txt").is_file() else None
        result["observed_identity"]["model_provider"] = "codex-cli / chatgpt-subscription"
        result["observed_identity"]["model_identity_unverified"] = True
        result["observed_identity"]["extra"] = {
            "cli": ver, "requested_model": MODEL, "effort": EFFORT, "elapsed_s": elapsed,
            "note": "订阅通道不返回模型回显，模型身份以启动参数为准（未由服务端确认）",
        }

        for p in (out, workdir / "raw_reply.txt", workdir / "prompt.txt"):
            result["outputs"].append({"path": str(p), "bytes": p.stat().st_size, "sha256": sha256_file(p)})
        print(f"RESULT {task['task_id']} exit=0 channel=codex-subscription model={MODEL} elapsed={elapsed}s outputs={len(result['outputs'])}")
    except Exception as exc:  # noqa: BLE001
        result["exit_code"] = 1
        result["failure_reason"] = str(exc)
        print(f"RESULT {task['task_id']} exit=1 reason={exc}")
        traceback.print_exc(file=sys.stderr)
    finally:
        result["finished_at"] = now()
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
