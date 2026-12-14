#!/usr/bin/env python3
"""executor_deepseek.py — DeepSeek 直连执行器（走 api.deepseek.com，不依赖 DSH/Bot 群）。

与 mock_executor 同一契约：读 request.json → 干活 → 写 result.json（source=executor-emitted）。
区别：它是真实模型执行；模型身份由响应回显（response.model），不是自报。

密钥来源（按优先级）：
  1. 环境变量 GULI_DEEPSEEK_API_KEY
  2. 环境变量 DEEPSEEK_API_KEY
  3. ~/.dsh/.credentials.yaml 的 refs.DEEPSEEK_API_KEY
只读取、不打印、不落盘。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import traceback
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_identity import collect  # noqa: E402

API = os.environ.get("GULI_DEEPSEEK_ENDPOINT", "https://api.deepseek.com/v1/chat/completions")
MODEL = os.environ.get("GULI_DEEPSEEK_MODEL", "deepseek-flash")
MAX_TOKENS = int(os.environ.get("GULI_DEEPSEEK_MAX_TOKENS", "20000"))
# deepseek-flash 属推理模型：预算小时 reasoning 会把 completion 额度吃光（实测 800/6000 都空回执）
THINKING = os.environ.get("GULI_DEEPSEEK_THINKING", "off").lower()
CRED = Path.home() / ".dsh" / ".credentials.yaml"


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def api_key() -> str:
    for env in ("GULI_DEEPSEEK_API_KEY", "DEEPSEEK_API_KEY"):
        v = (os.environ.get(env) or "").strip()
        if v:
            return v
    if CRED.is_file():
        lines = CRED.read_text(encoding="utf-8").splitlines()
        try:
            start = next(i for i, l in enumerate(lines) if l.strip() == "refs:")
        except StopIteration:
            start = -1
        for l in lines[start + 1:]:
            if not l.strip():
                break
            k, _, v = l.partition(":")
            if k.strip() == "DEEPSEEK_API_KEY":
                return v.strip().strip("'").strip('"')
    raise RuntimeError("找不到 DeepSeek key（GULI_DEEPSEEK_API_KEY / DEEPSEEK_API_KEY / credentials refs）")


def required_fields(task: dict) -> tuple[list[str], list[str]]:
    """从 checks 反推契约：需要哪些字段、哪些字段必须等于定值。"""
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
        "数据（内联，勿读其他文件、勿访问网络）：",
        *body,
        "输出要求：",
        "1) 只输出一个 JSON 对象，不要代码块标记，不要解释。",
        f"2) JSON 必须包含字段：{key_list}。",
        *([f"3) {p}" for p in pinned] if pinned else []),
    ]
    return "\n".join(lines)


def call_api(prompt: str, key: str, timeout: float = 120.0) -> tuple[dict, str, str]:
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "你是严格的执行器：只按契约输出 JSON，不解释、不寒暄。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0,
        "max_tokens": MAX_TOKENS,
    }
    if THINKING == "off":
        payload["thinking"] = {"type": "disabled"}
    req = urllib.request.Request(
        API, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"API 返回 {exc.code}: {detail}")
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"请求失败: {exc}")
    text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    finish = ((data.get("choices") or [{}])[0].get("finish_reason")) or ""
    if not text:
        reasoning = ((data.get("choices") or [{}])[0].get("message") or {}).get("reasoning_content") or ""
        raise RuntimeError(f"content 为空（reasoning {len(reasoning)} 字，finish={finish}）：预算被推理吃掉，不按空回执判定")
    return data, text, finish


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
    ap.add_argument("--executor", default="deepseek-api")
    args = ap.parse_args()

    workdir, outdir = Path(args.workdir).resolve(), Path(args.outdir).resolve()
    task = json.loads(Path(args.task_file).read_text(encoding="utf-8"))
    inputs = [Path(p) for p in task["input_files"]]
    started = now()
    result = {
        "task_id": task["task_id"], "attempt_id": task["attempt_id"],
        "executor": "deepseek-api", "exit_code": 0, "started_at": started, "finished_at": None,
        "outputs": [], "source": "executor-emitted",
        "observed_identity": collect("deepseek-api"),
        "claimed_identity": {"agent": task.get("assigned_agent"), "model": MODEL,
                             "endpoint": API, "declared_executor": args.executor},
        "stdout_sha256": None, "stderr_sha256": None,
    }

    try:
        for p in inputs:
            expect = (task.get("input_hashes") or {}).get(p.name)
            if expect and sha256_file(p) != expect:
                raise ValueError(f"输入哈希不符: {p.name}")

        prompt = build_prompt(task, inputs)
        (workdir / "prompt.txt").write_text(prompt, encoding="utf-8")
        t0 = time.time()
        data, text, finish = call_api(prompt, api_key())
        elapsed = round(time.time() - t0, 3)
        (workdir / "raw_reply.txt").write_text(text, encoding="utf-8")
        if finish == "length":
            raise RuntimeError(f"输出被截断（finish_reason=length，max_tokens={MAX_TOKENS}），截断内容不可作为交付物")

        payload = parse_json(text)
        payload.setdefault("task_id", task["task_id"])
        out = workdir / "result_from_executor.json"
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

        usage = data.get("usage") or {}
        echo = data.get("model")
        result["observed_identity"]["model_provider"] = "api.deepseek.com"
        result["observed_identity"]["model_identity_unverified"] = False
        result["observed_identity"]["extra"] = {
            "response_model": echo, "response_id": data.get("id"), "elapsed_s": elapsed,
            "usage": usage, "note": "模型身份来自响应回显，不是执行器自报",
        }

        for p in (out, workdir / "raw_reply.txt", workdir / "prompt.txt"):
            result["outputs"].append({"path": str(p), "bytes": p.stat().st_size, "sha256": sha256_file(p)})
        print(f"RESULT {task['task_id']} exit=0 model={echo} elapsed={elapsed}s outputs={len(result['outputs'])}")
        print(f"TOKENS {usage.get('prompt_tokens')}/{usage.get('completion_tokens')}")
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
