"""把执行器给出的多文件产物落到仓库，并算每个文件的 sha256。

执行器只能写自己的证据目录，不能直接改仓库；本脚本做"归位"这一步。
约定的产物格式（执行器输出）：
    {"files": [{"path": "sites/guliinfo/index.html", "content": "<html>..."}, ...]}

安全边界：
- 路径必须在项目目录内，且只允许写在白名单前缀下（默认 sites/、content/、data/）；
- 拒绝绝对路径、拒绝 `..`、拒绝覆盖已有但哈希不同的文件（除非 --force）。

用法：
    python scripts/geo_promote_files.py <result.json> [--prefix sites/ content/] [--force] \\
        [--task GULI-GEO-002 --attempt A02 --note "改文案"]
给了 --task/--attempt 就在落盘前记改前基线、落盘后记变更记录。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_PREFIX = ("sites/", "content/", "data/")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--prefix", nargs="+", default=list(DEFAULT_PREFIX))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--task", default="")
    ap.add_argument("--attempt", default="")
    ap.add_argument("--note", default="")
    a = ap.parse_args(argv[1:])

    with open(a.source, encoding="utf-8") as fh:
        data = json.load(fh)
    files = data.get("files") or data.get("outputs") or []
    if not files:
        print("[ERR] 产物里没有 files 数组")
        return 1

    queue = []
    for item in files:
        rel = str(item.get("path") or "").replace("\\", "/").lstrip("./")
        body = item.get("content")
        if not rel or body is None:
            print(f"[ERR] 条目缺 path/content: {item.get('path')!r}")
            return 1
        if rel.startswith("/") or ".." in rel.split("/"):
            print(f"[ERR] 非法路径: {rel}")
            return 1
        if not any(rel.startswith(p) for p in a.prefix):
            print(f"[ERR] 路径不在白名单 {a.prefix} 内: {rel}")
            return 1
        dst = os.path.join(ROOT, rel)
        if os.path.exists(dst) and not a.force:
            old = hashlib.sha256(open(dst, "rb").read()).hexdigest()
            new = hashlib.sha256(body.encode("utf-8")).hexdigest()
            if old != new:
                print(f"[ERR] 已存在且内容不同，拒绝覆盖（加 --force 可覆盖）: {rel}")
                return 1
        queue.append((rel, dst, body))

    # 落盘前先抓基线：覆盖之后"改前"就没了，复审也就无从核"只动了这些文件"
    if a.task and a.attempt:
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from geo_baseline import capture  # noqa: PLC0415

        capture([dst for _, dst, _ in queue], task=a.task, attempt=a.attempt,
                note=a.note or "多文件归位前基线")

    rows = []
    for rel, dst, body in queue:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(body)
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
        rows.append((rel, len(body.encode("utf-8")), digest))

    if a.task and a.attempt:
        from geo_baseline import record_change, record_delivery  # noqa: PLC0415

        record_change([os.path.join(ROOT, rel) for rel, _, _ in queue], task=a.task,
                      attempt=a.attempt, note=a.note or "多文件归位变更记录")
        record_delivery([os.path.join(ROOT, rel) for rel, _, _ in queue], task=a.task, attempt=a.attempt)

    for rel, size, digest in rows:
        print(f"[OK] {rel}  {size} 字节  sha256={digest[:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))