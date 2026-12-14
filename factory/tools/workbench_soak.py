# -*- coding: utf-8 -*-
"""工作台稳定性压测：只读打 8802，写入打 8803（副本库）。

看三件事：请求会不会挂、延迟会不会飙、并发写会不会把账本弄坏。
"""
import json
import os
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

READ = "http://127.0.0.1:8802/"
WRITE = "http://127.0.0.1:8803"
TOKEN = open(".workbench-token", encoding="utf-8").read().strip()

lat, codes = [], {}
lock = threading.Lock()


def hit(url, body=None):
    t0 = time.perf_counter()
    req = urllib.request.Request(url, method="GET")
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST",
                                     headers={"Content-Type": "application/json",
                                              "X-Guli-Token": TOKEN})
    code = 0
    try:
        with urllib.request.urlopen(req, data, timeout=60) as r:
            r.read()
            code = r.status
    except urllib.error.HTTPError as exc:
        code = exc.code
        exc.read()
    except Exception as exc:  # noqa: BLE001
        code = f"ERR:{type(exc).__name__}"
    ms = (time.perf_counter() - t0) * 1000
    with lock:
        lat.append(ms)
        codes[code] = codes.get(code, 0) + 1
    return code


def pct(values, p):
    s = sorted(values)
    return s[min(len(s) - 1, int(len(s) * p / 100))]


def main():
    print("=== A. 只读压测 8802（GET 页面，每页重渲染一次台账）===")
    lat.clear(); codes.clear()
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=40) as ex:
        list(ex.map(lambda _: hit(READ), range(400)))
    dt = time.perf_counter() - t0
    print(f"  请求 400 次，用时 {dt:.2f}s，吞吐 {400/dt:.1f} req/s")
    print(f"  状态分布 {codes}")
    print(f"  延迟 p50 {pct(lat,50):.0f}ms  p95 {pct(lat,95):.0f}ms  max {max(lat):.0f}ms")

    print("=== B. 并发写压测 8803（草稿 add→drop，成对 60 轮）===")
    lat.clear(); codes.clear()

    def cycle(i):
        tid = f"GULI-GEO-{1000 + i}"
        hit(f"{WRITE}/api/draft", {"project": "GULI-GEO", "task_id": tid,
                                   "title": f"压测草稿 {i}", "criteria": []})
        hit(f"{WRITE}/api/drop", {"project": "GULI-GEO", "task_id": tid})

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=12) as ex:
        list(ex.map(cycle, range(60)))
    dt = time.perf_counter() - t0
    print(f"  写请求 120 次，用时 {dt:.2f}s")
    print(f"  状态分布 {codes}")
    print(f"  延迟 p50 {pct(lat,50):.0f}ms  p95 {pct(lat,95):.0f}ms  max {max(lat):.0f}ms")

    print("=== C. 账本完好性 ===")
    import sqlite3
    for label, db in (("真账本 8802", "factory.db"), ("副本 8803", ".scratch-live.db")):
        c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        ic = c.execute("PRAGMA integrity_check").fetchone()[0]
        left = c.execute("select count(*) from task_drafts where task_id like 'GULI-GEO-1%'").fetchone()[0]
        tasks = c.execute("select count(*) from tasks").fetchone()[0]
        c.close()
        print(f"  {label}: integrity={ic} 任务 {tasks} 单 残留压测草稿 {left} 条")

    print("=== D. 压测后是否还活着 ===")
    print(f"  GET 8802 -> {hit(READ)}")


if __name__ == "__main__":
    main()