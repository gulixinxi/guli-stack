#!/usr/bin/env python3
"""collect_identity.py — 执行器身份采集器（系统观测，不依赖自报）。

输出 observed_identity JSON：
  pid / ppid / machine_fp / host_fp / user_fp / python_version / cwd /
  model_provider / collected_at

诚实边界：模型身份无法从进程层面稳定采集，model_provider 只在环境变量
GULI_MODEL_PROVIDER 存在时给出，否则为 null 并置 model_identity_unverified=true。
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
from datetime import datetime

SALT = b"guli-factory-identity-v1"


def _fp(value: str) -> str:
    return hashlib.sha256(SALT + value.encode("utf-8")).hexdigest()[:16]


def machine_fp() -> str:
    raw = "|".join(
        [
            platform.node(),
            platform.machine(),
            os.environ.get("USERNAME") or os.environ.get("USER") or "",
            platform.system(),
        ]
    )
    return _fp(raw)


def collect(executor: str | None = None, extra: dict | None = None) -> dict:
    model = os.environ.get("GULI_MODEL_PROVIDER") or None
    data = {
        "pid": os.getpid(),
        "ppid": os.getppid(),
        "machine_fp": machine_fp(),
        "host_fp": _fp(platform.node()),
        "user_fp": _fp(os.environ.get("USERNAME") or os.environ.get("USER") or "unknown"),
        "python_version": platform.python_version(),
        "cwd": os.getcwd(),
        "model_provider": model,
        "model_identity_unverified": model is None,
        "executor_declared": executor,
        "collected_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    if extra:
        data["extra"] = extra
    return data


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    executor = argv[0] if argv else None
    json.dump(collect(executor), sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
