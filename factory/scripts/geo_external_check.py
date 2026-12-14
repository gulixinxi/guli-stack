"""取"外部操作"的可观测证据：本机端口、域名解析、仓库推送状态。

复审会问"怎么证明没部署、没解析域名、没碰服务器"。完全证否做不到，但可以把能观测的三件事
拍成凭据，其余明确写 NOT_RUN，别让"没说"被读成"做了"。

用法：
    python scripts/geo_external_check.py --task GULI-GEO-002 --attempt A04
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _netstat() -> list[str]:
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [ln.strip() for ln in out.splitlines() if ":8810" in ln or ":80 " in ln or ":443" in ln]


def _dns(name: str) -> dict:
    try:
        return {"name": name, "resolved": True, "addresses": socket.gethostbyname_ex(name)[2]}
    except socket.gaierror as exc:
        return {"name": name, "resolved": False, "error": str(exc)}


def _git(*args: str) -> str:
    try:
        r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=30)
        return (r.stdout or r.stderr).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return f"unavailable: {exc}"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--attempt", required=True)
    ap.add_argument("--site-dir", default=os.path.join(ROOT, "sites", "guliinfo"))
    a = ap.parse_args(argv[1:])

    ev = os.path.join(ROOT, "evidence", a.task, a.attempt)
    os.makedirs(ev, exist_ok=True)
    payload = {
        "task_id": a.task,
        "attempt_id": a.attempt,
        "at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "declared": {
            "deploy": "NOT_RUN",
            "dns_record_change": "NOT_RUN",
            "dns_query": "READ_ONLY_PROBE（只做解析查询，不改任何解析记录）",
            "server_change": "NOT_RUN",
            "note": "本轮只在本地改 sites/guliinfo 文案；未部署、未改解析记录、未登录服务器。"
                    "下面的 DNS 查询是只读探测，用于说明当前域名解析状态，不是解析变更操作。",
        },
        "observed": {
            "listening_on_8810_or_web": _netstat(),
            "dns": _dns("guliinfo.com"),
            "git_status_sites": _git("status", "--porcelain", "sites/guliinfo"),
            "git_remote": _git("remote", "-v"),
            "git_last_commit": _git("log", "-1", "--oneline"),
            "site_dir": a.site_dir,
            "site_files": sorted(os.listdir(a.site_dir)) if os.path.isdir(a.site_dir) else [],
        },
        "limits": [
            "本文件只覆盖：本机监听端口、域名解析查询结果、仓库推送状态、站点目录文件清单。",
            "覆盖不到：其他机器、他人代做的操作。这类事项按 declared 里的 NOT_RUN 声明为准，"
            "本文件不声称已证否，也不据此推断发生过。",
        ],
    }
    out = os.path.join(ev, "external_ops.json")
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    try:
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import taskctl as T  # noqa: PLC0415

        con = T.connect()
        T.ledger_append(a.task, a.attempt, "external_ops", "taskctl",
                        {"file": out, "sha256": T.sha256_file(Path(out)), "declared": payload["declared"]})
        con.commit()
        con.close()
    except Exception as exc:  # noqa: BLE001
        print(f"[WARN] 已写凭据但未入账本: {exc}")

    print(f"[OK] 外部操作凭据 {out}")
    print(f"     DNS guliinfo.com: {payload['observed']['dns']}")
    print(f"     监听行数: {len(payload['observed']['listening_on_8810_or_web'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))