# -*- coding: utf-8 -*-
"""谷粒软件工厂 · 工单工作台

回答一个问题的样张：「最终的整个系统 UI 长什么样」。
读 factory.db 渲染；写操作只走三个按钮，且一律转调 taskctl——面板与终端共用一条落库路径。

用法：
    python scripts\\workbench.py                # 文本摘要
    python scripts\\workbench.py --serve 8802   # 浏览器看 http://127.0.0.1:8802
"""
import argparse
import html
import json
import os
import re
import secrets
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "factory.db")
DOCS = os.path.join(ROOT, "docs", "projects")

TERMINAL = ("VERIFIED", "OWNER_APPROVED", "CANCELLED")
STAGES = ["访谈", "需求 PRD", "需求确认", "拆单", "执行", "验收", "签收"]

# 项目中文名（台账里没有的用 id）
PROJECT_NAMES = {
    "GULI-BRIDGE": "谷粒桥信息",
    "GULI-GEO": "GEO 推广",
    "GULI-GASLI": "谷粒经营线",
    "GULI-MEMBER": "谷粒会员",
    "GULI-PILOT": "谷粒试点",
    "GL123": "gl123 站点",
    "LOCAL": "本机运维",
    "DEMO": "演示",
    "FACTORY": "工厂协议",
    "FACTORY-MCP": "工厂 MCP",
    "AUTOLOOP": "自动循环",
    "CODE-LAB": "代码实验",
    "GATE": "闸门",
}

# 项目类型：biz=业务在产｜test=协议自检/演示留下的单｜pending=有 PRD 还没拆单
# 只影响面板怎么分组展示，台账里的 project_id、单号、证据一律不动。
PROJECT_KIND = {
    "LOCAL": "biz", "GULI-GASLI": "biz", "GULI-BRIDGE": "biz",
    "GULI-GEO": "biz", "GL123": "biz", "GULI-MEMBER": "biz",
    "DEMO": "test", "FACTORY": "test", "FACTORY-MCP": "test",
    "AUTOLOOP": "test", "CODE-LAB": "test", "GATE": "test", "GULI-PILOT": "test",
    "DSH-OPS": "pending", "LIBRETAL": "pending",
}
KIND_CN = {"biz": "业务在产", "pending": "待启动", "test": "测试与演示"}
KIND_ORDER = {"biz": 0, "pending": 1, "test": 2}

STATUS_CN = {
    "PENDING": "待派", "ASSIGNED": "已派", "ACCEPTED": "已接", "RUNNING": "执行中",
    "COMPLETED": "待验收", "VERIFIED": "已验证", "OWNER_APPROVED": "已签收",
    "FAILED": "失败", "BLOCKED": "阻塞", "CANCELLED": "已取消",
}


def now_cn():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def read_prd(pid):
    """项目目录下的 PRD 类文档，取第一份。"""
    d = os.path.join(DOCS, pid)
    if not os.path.isdir(d):
        return None
    candidates = [os.path.join(d, n) for n in ("PRD.md", "CONTRACT.md")]
    rest = [os.path.join(d, fn) for fn in sorted(os.listdir(d))
            if fn.lower().endswith(".md") and re.search(r"BRIEF|CONTRACT|PRD", fn, re.I)]
    for p in candidates + rest:
        if not os.path.isfile(p):
            continue
        try:
            with open(p, "r", encoding="utf-8") as f:
                txt = f.read()
        except OSError:
            continue
        fn = os.path.basename(p)
        return {"file": fn, "title": fn.rsplit(".", 1)[0], "body": txt[:20000]}
    return None


def stage_of(prd, counts, total, ver=None, conf=None):
    """七段进度：true=完成，'wait'=待确认，false=未开始。"""
    s = [False] * 7
    s[0] = bool(prd) or total > 0                              # 访谈
    s[1] = bool(prd) or bool(ver)                              # 需求 PRD
    s[2] = True if conf else ("wait" if (prd or ver) else False)  # 需求确认
    s[3] = total > 0                                            # 拆单
    s[4] = (counts.get("RUNNING", 0) + counts.get("COMPLETED", 0) + counts.get("VERIFIED", 0)
            + counts.get("OWNER_APPROVED", 0) + counts.get("FAILED", 0)) > 0
    s[5] = (counts.get("VERIFIED", 0) + counts.get("OWNER_APPROVED", 0)) > 0
    s[6] = counts.get("OWNER_APPROVED", 0) > 0
    return s


def unit_state(statuses):
    if not statuses:
        return "未开始"
    if any(s in ("RUNNING", "COMPLETED", "ASSIGNED", "ACCEPTED") for s in statuses):
        return "进行中"
    if any(s == "FAILED" for s in statuses):
        return "有问题"
    if all(s in ("VERIFIED", "OWNER_APPROVED", "CANCELLED") for s in statuses):
        return "已完成"
    return "待开跑"


def load():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    tasks = [dict(r) for r in con.execute(
        "select task_id,project_id,title,task_type,execution_status,executor,attempt_id,"
        "review_verdict,review_required,updated_at,created_at,weight,unit_id,prd_version "
        "from tasks order by project_id, created_at desc")]
    att = {}
    for r in con.execute("select task_id,count(*) n from attempts group by task_id"):
        att[r["task_id"]] = r["n"]
    evs = {}
    for r in con.execute("select task_id,ts,from_status,to_status,actor,note from events "
                         "order by ts desc limit 600"):
        evs.setdefault(r["task_id"], []).append(dict(r))
    pending = []
    for r in con.execute("select id,task_id,expires_at,status,note from approval_requests "
                         "where status='pending' order by requested_at desc"):
        pending.append(dict(r))
    prds, confirms = {}, {}
    try:
        for r in con.execute("select project_id,version,bundle_hash,docs,status,created_at,"
                             "created_by,note from prd_versions"):
            cur = prds.get(r["project_id"])
            if cur is None or r["version"] > cur["version"]:
                prds[r["project_id"]] = dict(r)
        for r in con.execute("select project_id,version,bundle_hash,confirmed_by,confirmed_at,note "
                             "from prd_confirms"):
            confirms[(r["project_id"], r["version"])] = dict(r)
    except sqlite3.Error:
        pass  # 老库还没有需求层表
    unit_rows = []
    try:
        unit_rows = [dict(r) for r in con.execute(
            "select project_id,unit_id,parent,name,kind,order_no from units "
            "order by order_no, unit_id")]
    except sqlite3.Error:
        pass
    draft_rows = []
    try:
        draft_rows = [dict(r) for r in con.execute(
            "select project_id,task_id,title,task_type,executor,agent,unit_id,review,"
            "criteria,note,updated_at,checks from task_drafts order by task_id")]
    except sqlite3.Error:
        pass
    con.close()

    def prd_state(pid):
        ver = prds.get(pid)
        conf = confirms.get((pid, ver["version"])) if ver else None
        return ver, conf

    by = {}
    for t in tasks:
        by.setdefault(t["project_id"], []).append(t)

    def drafts_of(pid):
        out = []
        for d in draft_rows:
            if d["project_id"] != pid:
                continue
            crit = json.loads(d["criteria"] or "[]")
            try:
                checks = json.loads(d.get("checks") or "[]")
            except (TypeError, ValueError):
                checks = []
            out.append({"task_id": d["task_id"], "title": d["title"], "type": d["task_type"],
                        "executor": d["executor"], "unit": d["unit_id"] or "",
                        "review": bool(d["review"]), "criteria": crit, "need": not crit,
                        "checks": checks,
                        "note": d["note"], "updated_at": d["updated_at"]})
        return out

    projects = []
    for pid, rows in by.items():
        counts = {}
        for t in rows:
            counts[t["execution_status"]] = counts.get(t["execution_status"], 0) + 1
        prd = read_prd(pid)
        ver, conf = prd_state(pid)
        for t in rows:
            t["attempts"] = att.get(t["task_id"], 0)
            t["status_cn"] = STATUS_CN.get(t["execution_status"], t["execution_status"])
            t["events"] = evs.get(t["task_id"], [])[:8]
        us = []
        for u in [x for x in unit_rows if x["project_id"] == pid]:
            bound = [t for t in rows if t.get("unit_id") == u["unit_id"]]
            u = dict(u)
            u["tasks"] = [t["task_id"] for t in bound]
            u["done"] = sum(1 for t in bound
                            if t["execution_status"] in ("VERIFIED", "OWNER_APPROVED"))
            u["state"] = unit_state([t["execution_status"] for t in bound])
            us.append(u)
        projects.append({
            "id": pid, "name": PROJECT_NAMES.get(pid, pid), "tasks": rows,
            "counts": counts, "total": len(rows), "prd": prd,
            "kind": PROJECT_KIND.get(pid, "biz"),
            "prd_ver": ver, "prd_confirm": conf, "units": us, "drafts": drafts_of(pid),
            "stage": stage_of(prd, counts, len(rows), ver, conf),
        })

    # 有 PRD、台账里 0 单的项目也要显示（需求层存在、还没拆单）
    if os.path.isdir(DOCS):
        for pid in sorted(os.listdir(DOCS)):
            if pid in by:
                continue
            prd = read_prd(pid)
            if not prd:
                continue
            ver, conf = prd_state(pid)
            us = []
            for u in [x for x in unit_rows if x["project_id"] == pid]:
                u = dict(u)
                u["tasks"] = []
                u["done"] = 0
                u["state"] = unit_state([])
                us.append(u)
            projects.append({
                "id": pid, "name": PROJECT_NAMES.get(pid, pid), "tasks": [],
                "counts": {}, "total": 0, "prd": prd,
                "kind": PROJECT_KIND.get(pid, "pending"),
                "prd_ver": ver, "prd_confirm": conf, "units": us, "drafts": drafts_of(pid),
                "stage": stage_of(prd, {}, 0, ver, conf),
            })

    projects.sort(key=lambda p: (KIND_ORDER.get(p["kind"], 0), -p["total"], p["id"]))
    todo = []
    for p in projects:
        ver = p.get("prd_ver")
        if ver and not p.get("prd_confirm") and ver["status"] == "frozen":
            todo.append({"kind": "需求确认", "id": p["id"],
                         "text": "确认《%s》v%d" % (p["prd"]["title"] if p["prd"] else p["id"],
                                                   ver["version"])})
        elif p["prd"] and not ver and p["total"] == 0:
            todo.append({"kind": "需求确认", "id": p["id"],
                         "text": "冻结并确认《%s》的需求版本" % p["prd"]["title"]})
    for p in projects:
        for t in p["tasks"]:
            if t["execution_status"] == "VERIFIED" and (t.get("weight") or "standard") != "light":
                todo.append({"kind": "验收签收", "id": t["task_id"],
                             "text": t["title"] or t["task_id"]})
    for p in projects:
        for t in p["tasks"]:
            if t["execution_status"] == "RUNNING":
                todo.append({"kind": "停滞待查", "id": t["task_id"],
                             "text": (t["title"] or t["task_id"]) + "（执行中无回执）"})
    return {"projects": projects, "todo": todo, "pending": pending,
            "generated": now_cn()}


# ---------------------------------------------------------------- 页面
HTML = r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>谷粒软件工厂 · 工单工作台</title>
<style>
:root{color-scheme:dark;--bg:#0e1117;--side:#171b23;--mid:#131720;--edge:#2b3441;--muted:#94a3b8;
--text:#e8eefb;--teal:#7bf0cc;--teal2:#25987e;--warn:#e0a94a;--bad:#d4636f;--ok:#4ea87f}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:13px/1.5 system-ui,"Microsoft YaHei",sans-serif}
header{display:grid;grid-template-columns:auto auto minmax(0,1fr) auto;align-items:center;gap:14px;padding:9px 14px;border-bottom:1px solid var(--edge);background:#11151e;position:sticky;top:0;z-index:9}
.brand{display:flex;align-items:center;gap:9px;font-weight:700;font-size:14px;white-space:nowrap;flex:0 0 auto}
.brand i{font-style:normal;display:grid;place-items:center;width:26px;height:26px;border-radius:7px;background:var(--teal2);color:#04150f;font-weight:800}
.tag{border:1px solid var(--edge);border-radius:20px;padding:1px 8px;color:#b9c6d8;font-size:11px}
.stages{display:flex;gap:0;min-width:0;overflow:hidden}
.st{display:flex;align-items:center;gap:6px;padding:4px 9px;border:1px solid var(--edge);border-left:none;background:#151b25;font-size:11px;color:#8e9dae;white-space:nowrap}
.st:first-child{border-left:1px solid var(--edge);border-radius:6px 0 0 6px}
.st:last-child{border-radius:0 6px 6px 0}
.st b{display:grid;place-items:center;width:15px;height:15px;border-radius:50%;background:#243040;color:#9fb0c4;font-size:10px}
.st.on{background:#14322b;border-color:#2f6b58;color:#bdf3e2}
.st.on b{background:var(--teal2);color:#04150f}
.st.wait{background:#33280f;border-color:#6b5220;color:#f0d29a}
.st.wait b{background:#8a6620;color:#1a1204}
.kpis{display:flex;gap:12px;font-size:11px;color:var(--muted);white-space:nowrap}
.kpis b{color:var(--text);font-size:13px}
main{display:grid;height:calc(100vh - 46px)}
.split{position:relative;cursor:col-resize;background:#11161e;touch-action:none}
.split::after{content:"";position:absolute;left:2px;top:0;bottom:0;width:2px;background:#2b3441;transition:background .15s}
.split:hover::after,.split.drag::after{background:#4fae8d;width:3px;left:1.5px}
.rail{border-right:1px solid var(--edge);background:var(--side);overflow:auto;padding:10px 9px 60px}
.mid{border-right:1px solid var(--edge);background:var(--mid);overflow:auto;padding:11px 12px 70px}
.lbl{font-size:10px;letter-spacing:.12em;color:#7d8b9d;font-weight:700;margin:2px 0 6px}
.pbtn{display:block;width:100%;text-align:left;background:#1b2330;border:1px solid #313b4b;border-radius:7px;padding:6px 8px;margin-bottom:5px;color:#dce6f2;cursor:pointer}
.khead{display:flex;justify-content:space-between;align-items:baseline;margin:9px 0 5px;padding:3px 6px;border-left:2px solid #3d5a6c;color:#9fb2c6;font-size:11px;cursor:pointer;user-select:none}
.khead:hover{color:#dce6f2;border-left-color:#53ba9c}
.khead em{font-style:normal;color:#6f8296;font-size:10px}
.pbtn[aria-pressed=true]{background:#1d3b34;border-color:#3f9a84}
.pbtn b{display:block;font-size:12.5px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pbtn span{color:#8fa0b3;font-size:10.5px}
.nbtn{display:flex;align-items:center;gap:7px;width:100%;text-align:left;background:transparent;border:1px solid transparent;border-radius:6px;padding:4px 6px;color:#cfdae8;cursor:pointer;font-size:12px}
.nbtn:hover{background:#1e2734}
.nbtn[aria-pressed=true]{background:#1d3a33;border-color:#357f6b}
.nbtn b{font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1}
.dot{width:7px;height:7px;border-radius:50%;flex:none;background:#6b7280}
.dot.RUNNING{background:#5aa9e6}.dot.COMPLETED{background:var(--warn)}.dot.VERIFIED{background:var(--teal)}
.dot.OWNER_APPROVED{background:var(--ok)}.dot.FAILED{background:var(--bad)}.dot.CANCELLED{background:#4b5563}
.dot.PENDING,.dot.ASSIGNED,.dot.ACCEPTED{background:#8b7fd4}.dot.BLOCKED{background:#c98b3a}
.card{background:#1a212c;border:1px solid var(--edge);border-radius:8px;padding:9px;margin-bottom:8px}
.card h3{margin:0 0 6px;font-size:12.5px;color:#cfe3ea;font-weight:600;display:flex;justify-content:space-between;gap:6px}
.kv{display:grid;grid-template-columns:62px 1fr;gap:4px 8px;font-size:11.5px;color:#c6d2e0}
.kv i{font-style:normal;color:#8798aa}
.mono{font-family:ui-monospace,Consolas,monospace;font-size:10.5px;color:#a9d8c8;word-break:break-all}
.ev{border-top:1px solid #2a3444;padding:4px 0;font-size:11px;color:#b9c6d5}
.ev b{color:#d8e5f2;font-weight:600}
.ev small{color:#7f8fa2}
.canvas{display:grid;grid-template-rows:auto minmax(0,1fr) auto;min-width:0;background:#0f151c}
.bar{display:flex;align-items:center;gap:6px;padding:8px 10px;border-bottom:1px solid var(--edge);background:#121922;flex-wrap:wrap}
.tab{border:1px solid #3a4b5c;background:#192633;border-radius:6px;padding:4px 10px;color:#c3d2e2;cursor:pointer;font-size:12px}
.tab[aria-pressed=true]{background:#245748;border-color:#53ba9c;color:#fff;font-weight:600}
.hint{margin-left:auto;color:#7f8fa2;font-size:11px}
.stage-wrap{overflow:auto;min-height:0;position:relative;background-image:radial-gradient(#233040 1px,transparent 1px);background-size:18px 18px}
svg.lines{position:absolute;left:0;top:0;pointer-events:none}
.node{position:absolute;border:1px solid #47606f;background:#1a2a35;border-radius:8px;padding:6px 8px;text-align:left;color:#e2ecf6;cursor:pointer;overflow:hidden;box-shadow:0 3px 12px #0006}
.node b{display:block;font-size:12px;line-height:1.25;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.node.l2 b{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;white-space:normal;word-break:break-word}
.node small{display:block;font-size:10.5px;color:#a9bccd;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.node.prd{background:#16412f;border-color:#57a87f}
.node.todo{background:#3a2f17;border-color:#a9852f}
.node.run{background:#16303f;border-color:#4d93b8}
.node.ver{background:#123a33;border-color:#4fae8d}
.node.ok{background:#15342a;border-color:#3f8f6c}
.node.bad{background:#3d1f26;border-color:#b45a66}
.node.wait{background:#232736;border-color:#5d6889}
.node[aria-pressed=true]{outline:2px solid #eafcff;outline-offset:2px}
.lane{position:absolute;font-size:11px;color:#8aa0b4;letter-spacing:.05em;font-weight:700}
.doc{position:absolute;inset:0;overflow:auto;padding:16px 18px;background:#10171f}
.doc{font:12.5px/1.75 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif;color:#cfdae6;background:#151d27;border:1px solid var(--edge);border-radius:8px;padding:14px 16px;overflow:auto}
.doc h2,.doc h3,.doc h4{margin:13px 0 7px;color:#eaf2fb;line-height:1.35}
.doc h2{font-size:15px;border-bottom:1px solid #26303c;padding-bottom:5px}
.doc h3{font-size:13.5px}
.doc h4{font-size:12.5px;color:#a9bccd}
.doc p{margin:0 0 8px}
.doc ul,.doc ol{margin:0 0 9px;padding-left:19px}
.doc li{margin:2px 0}
.doc blockquote{margin:0 0 9px;padding:2px 0 2px 10px;border-left:2px solid #3f9a84;color:#9fb2c4;font-size:12px}
.doc code{font-family:ui-monospace,Consolas,monospace;background:#1d2734;border:1px solid #2b3644;border-radius:4px;padding:0 4px;font-size:11.5px;color:#8fd6bd}
.doc h2{margin:0 0 8px;font-size:15px}
.btn{border:1px solid #4a8d7a;background:#1b4a3e;color:#d6f6ec;border-radius:6px;padding:5px 11px;cursor:pointer;font-size:12px}
.btn[disabled]{opacity:.55;cursor:not-allowed}
.btn.ghost{border-color:#3d4b5c;background:#1a222d;color:#c3d0de}
.dtable{width:100%;border-collapse:collapse;font-size:11.5px}
.dtable th{text-align:left;color:#8ea1b4;font-weight:600;border-bottom:1px solid #2b3441;padding:5px 6px;white-space:nowrap}
.dtable td{border-bottom:1px solid #232c38;padding:5px 6px;color:#cad6e3;vertical-align:top}
.footbar{display:flex;align-items:center;gap:10px;padding:7px 12px;border-top:1px solid var(--edge);background:#121922;font-size:12px;color:#c3d0de}
.footbar b{color:#f2d6a0}
.pill{border-radius:20px;padding:1px 7px;font-size:10.5px;border:1px solid #3b4a5c;color:#b9c7d6}
.pill.w{background:#3a2f17;border-color:#8a6b25;color:#f0d29a}
.pill.b{background:#3d1f26;border-color:#8f4753;color:#f0b8bf}
.pill.g{background:#173a2f;border-color:#3f8f6c;color:#a8e8cd}
.empty{color:#7f8fa2;font-size:12px;margin:6px 0}
.hidden{display:none}
.dlg{position:fixed;inset:0;background:#000a;display:none;place-items:center;z-index:20}
.dlg.on{display:grid}
.dlg .box{width:min(760px,93vw);max-height:88vh;overflow:auto;background:#161d28;border:1px solid #3b4b5c;border-radius:10px;padding:15px}
.dlg h2{margin:0 0 6px;font-size:15px}
.dlg label{display:block;font-size:11.5px;color:#9db0c3;margin:9px 0 3px}
.dlg input,.dlg textarea{width:100%;background:#0f1620;border:1px solid #33414f;border-radius:6px;color:#e2ecf6;padding:6px 8px;font:12px/1.55 ui-monospace,Consolas,monospace}
.dlg select{width:100%;background:#0f1620;border:1px solid #33414f;border-radius:6px;color:#e2ecf6;padding:6px 8px;font:12px/1.55 ui-monospace,Consolas,monospace}
.dlg textarea{min-height:300px;resize:vertical}
.dlg .row{display:flex;gap:8px;justify-content:flex-end;margin-top:11px}
.out{white-space:pre-wrap;font:11.5px/1.6 ui-monospace,Consolas,monospace;background:#0f1620;border:1px solid #2b3644;border-radius:6px;padding:8px;margin-top:10px;max-height:230px;overflow:auto;color:#bfe6d6}
.btn.mini{padding:2px 8px;font-size:11px}
.hbtns{display:flex;gap:8px;flex:0 0 auto;align-items:center}
.stallbox{position:fixed;left:16px;bottom:52px;z-index:40;max-width:420px;max-height:60vh;overflow:auto;
  background:#12161c;border:1px solid #2a3341;border-radius:10px;padding:10px 12px;box-shadow:0 12px 32px rgba(0,0,0,.5)}
.stallbox[hidden]{display:none}
.stallbox h4{margin:0 0 6px;font-size:12px;font-weight:600;color:#cbd5e1}
.stallbox .sb{display:block;width:100%;text-align:left;margin:4px 0;padding:5px 7px;border:1px solid #253040;
  border-radius:7px;background:#161b23;color:#d6dde8;font-size:12px;cursor:pointer}
.stallbox .sb:hover{border-color:#3b9d6e}
@media(max-width:1100px){.stages{display:none}}
@media(max-width:820px){
  header{grid-template-columns:auto 1fr;gap:8px}
  .hbtns{gap:6px;flex-wrap:wrap;justify-content:flex-end}
  .hbtns .btn{padding:3px 8px;font-size:11px}
  .kpis{display:none}
  .bar{flex-wrap:wrap;overflow:visible;height:auto}
}
</style></head><body>
<header>
  <div class="brand"><i>谷</i>谷粒软件工厂<span class="tag">工单工作台</span></div>
  <div class="stages" id="stages"></div>
  <div class="kpis" id="kpis"></div>
  <div class="hbtns"><button class="btn ghost" id="rf" title="重读台账，不刷新整页">↻ 刷新</button>
  <button class="btn ghost" id="hSearch" title="搜证据与文档全文">检索</button>
  <button class="btn ghost" id="hDoctor" title="路径/库/证据根/执行器自检">自检</button>
  <button class="btn ghost" id="np">＋ 新建项目</button>
  <button class="btn ghost" id="nd">＋ 拆单</button></div>
</header>
<main id="main">
  <aside class="rail">
    <div class="lbl">项目</div><div id="plist"></div>
    <div class="lbl" style="margin-top:12px">节点</div><div id="nlist"></div>
  </aside>
  <div class="split" data-k="1" title="拖动调宽 / 双击复位"></div>
  <section class="mid">
    <div class="lbl">当前节点</div><div id="node"></div>
    <div class="lbl" style="margin-top:12px">台账事件 · 非群聊</div><div id="events"></div>
  </section>
  <div class="split" data-k="2" title="拖动调宽 / 双击复位"></div>
  <section class="canvas">
    <div class="bar">
      <button class="tab" data-v="system" aria-pressed="true">系统框架</button>
      <button class="tab" data-v="unit" aria-pressed="false">功能单元</button>
      <button class="tab" data-v="flow" aria-pressed="false">任务方案</button>
      <button class="tab" data-v="proof" aria-pressed="false">证据</button>
      <button class="tab" data-v="prd" aria-pressed="false">PRD 与确认</button>
      <span class="hint" id="hint"></span>
    </div>
    <div class="stage-wrap" id="wrap"><svg class="lines" id="lines"></svg><div id="world"></div><div class="doc hidden" id="doc"></div></div>
    <div class="footbar" id="foot"></div>
  </section>
</main>
<div class="stallbox" id="stall" hidden></div>
<div class="dlg" id="dlg"><div class="box">
  <h2>新建项目</h2>
  <p class="empty">这一步只做「收 PRD + 冻结 v1」。确认需求是另一个按钮，签名仍然是你。</p>
  <label>项目编号（大写字母、数字、连字符）</label>
  <input id="npId" placeholder="GULI-TAX" autocomplete="off">
  <label>PRD 正文（八个必填小节：目标 / 受众 / 交付清单 / 语言与地区 / 不做 / 验收标准 / 素材与联系方式 / 上线与维护）</label>
  <textarea id="npText" spellcheck="false"></textarea>
  <div class="out hidden" id="npOut"></div>
  <div class="row"><button class="btn ghost" id="npCancel">取消</button><button class="btn" id="npGo">写入并冻结 v1</button></div>
</div></div>
<div class="dlg" id="dlg2"><div class="box">
  <h2>拆单</h2>
  <p class="empty">只填四样：单号、标题、验收标准、执行器。验收标准可以留空，但那单只是草稿——派不出去、跑不起来。</p>
  <label>单号（形如 GULI-TAX-003）</label>
  <input id="dId" placeholder="GULI-TAX-003" autocomplete="off">
  <label>标题（这单要交什么）</label>
  <input id="dTitle" placeholder="官网首页文案与结构化数据" autocomplete="off">
  <label>验收标准（一行一条；空着也能存，但存成草稿）</label>
  <textarea id="dCrit" spellcheck="false" style="min-height:110px" placeholder="index.html 含 Organization 与 FAQPage 两段 JSON-LD，字段齐全&#10;llms.txt 里不出现页面上没有的问答"></textarea>
  <label>机器校验（一行一条 JSON，挑填；例 {"type":"json_equals","file":"x.json","field":"a.b","value":1}）</label>
  <textarea id="dChk" spellcheck="false" style="min-height:64px" placeholder="可以留空。填写时必须每行一个合法 JSON，解析不了会当场驳回。"></textarea>
  <label>类型</label>
  <select id="dType"><option>content</option><option>code</option><option>design</option><option>test</option><option>prd</option><option>research</option><option>deploy</option><option>review</option></select>
  <label>执行器</label>
  <select id="dExec"><option>dsh-agent</option><option>codex</option><option>minimax-api</option><option>deepseek-api</option><option>doubao</option><option>workbuddy</option><option>mock</option></select>
  <label>挂到功能单元（可不选）</label>
  <select id="dUnit"><option value="">不挂</option></select>
  <label style="display:flex;align-items:center;gap:6px"><input type="checkbox" id="dReview" style="width:auto"> 要求独立复审（另一个模型签 PASS 才能验收）</label>
  <div class="out hidden" id="dOut"></div>
  <div class="row"><button class="btn ghost" id="dDel" style="margin-right:auto;display:none">删除这条草稿</button><button class="btn ghost" id="dCancel">取消</button><button class="btn ghost" id="dSave">只存草稿</button><button class="btn" id="dGo">存并转正</button></div>
</div></div>
<div class="dlg" id="dlg3"><div class="box" style="width:min(460px,92vw)">
  <h2>派单</h2>
  <p class="empty" id="aHead"></p>
  <label>岗位（槽位名，例如 执行01 / 复审01）</label>
  <input id="aAgent" value="执行01" autocomplete="off">
  <label>执行器（决定用哪个通道跑）</label>
  <select id="aExec"><option>dsh-agent</option><option>codex</option><option>minimax-api</option><option>deepseek-api</option><option>doubao</option><option>workbuddy</option><option>mock</option></select>
  <p class="empty" style="margin-top:8px">派单只到「已派」。开跑是另一个按钮：点了才真把活发给执行器。</p>
  <div class="out hidden" id="aOut"></div>
  <div class="row"><button class="btn ghost" id="aCancel">取消</button><button class="btn" id="aGo">派单</button></div>
</div></div>
<div class="dlg" id="dlg4"><div class="box">
  <h2>定版 <span class="empty" id="sHead"></span></h2>
  <p class="empty">按字节把审稿件拷成成品，哈希必须一致；免二次复审只允许纯删除，且要留理由与上一稿。</p>
  <label>审稿件（唯一真相，绝对路径）</label>
  <input id="sSrc" placeholder="D:\...\审稿\index.md" autocomplete="off">
  <label>成品（定版落点，绝对路径）</label>
  <input id="sDst" placeholder="D:\...\sites\index.html" autocomplete="off">
  <label style="display:flex;align-items:center;gap:6px"><input type="checkbox" id="sReg" style="width:auto"> 同时登记进本 attempt 的交付物指纹</label>
  <label style="display:flex;align-items:center;gap:6px"><input type="checkbox" id="sWaive" style="width:auto"> 免二次复审（必须填下面两栏，只允许纯删字）</label>
  <label>上一稿（免复审时必填）</label>
  <input id="sPrev" placeholder="D:\...\成品上一版" autocomplete="off">
  <label>复核员指定改了什么（免复审理由）</label>
  <input id="sReason" placeholder="例：删掉价格段三句" autocomplete="off">
  <div class="out hidden" id="sOut"></div>
  <div class="row"><button class="btn ghost" id="sCancel">取消</button><button class="btn" id="sGo">定版</button></div>
</div></div>
<div class="dlg" id="dlg5"><div class="box">
  <h2>补档 <span class="empty" id="tHead"></span></h2>
  <p class="empty">retry 之后把外部成品并进来，再走复审；已 COMPLETED 的单勾「只追加不改状态」。</p>
  <label>成品文件（一行一个绝对路径）</label>
  <textarea id="tFiles" spellcheck="false" style="min-height:90px" placeholder="D:\...\out\index.html"></textarea>
  <label>备注</label>
  <input id="tNote" placeholder="这批是哪次改的" autocomplete="off">
  <label style="display:flex;align-items:center;gap:6px"><input type="checkbox" id="tAppend" style="width:auto"> 只追加进交付指纹，不改状态（单已 COMPLETED 时用）</label>
  <div class="out hidden" id="tOut"></div>
  <div class="row"><button class="btn ghost" id="tCancel">取消</button><button class="btn" id="tGo">补档</button></div>
</div></div>
<div class="dlg" id="dlg6"><div class="box">
  <h2>补单（导入旧任务）</h2>
  <p class="empty">把协议建立之前就干完的活登记进台账。只记事实：不动它原来的证据，也不伪造状态机。</p>
  <label>单号</label><input id="adId" placeholder="GULI-LEGACY-001" autocomplete="off">
  <label>项目</label><input id="adProj" placeholder="LOCAL" autocomplete="off">
  <label>标题</label><input id="adTitle" placeholder="这单当时交的是什么" autocomplete="off">
  <label>执行者（人或模型名）</label><input id="adAgent" value="外部" autocomplete="off">
  <label>类型</label><select id="adType"><option>content</option><option>code</option><option>design</option><option>test</option><option>prd</option><option>research</option><option>deploy</option><option>review</option></select>
  <label>执行器</label><select id="adExec"><option>dsh-agent</option><option>codex</option><option>minimax-api</option><option>deepseek-api</option><option>doubao</option><option>workbuddy</option><option>mock</option></select>
  <label>原尝试编号</label><input id="adAtt" placeholder="A03-2" autocomplete="off">
  <label>原始证据目录（绝对路径）</label><input id="adEv" placeholder="D:\...\evidence\XXX\A03-2" autocomplete="off">
  <label>登记状态</label><select id="adStatus"><option>VERIFIED</option><option>COMPLETED</option><option>OWNER_APPROVED</option><option>FAILED</option><option>CANCELLED</option></select>
  <label>成品文件（一行一个，可留空）</label><textarea id="adOuts" spellcheck="false" style="min-height:70px"></textarea>
  <label>验收标准（一行一条）</label><textarea id="adCrit" spellcheck="false" style="min-height:60px"></textarea>
  <div class="out hidden" id="adMsg"></div>
  <div class="row"><button class="btn ghost" id="adCancel">取消</button><button class="btn" id="adGo">登记</button></div>
</div></div>
<div class="dlg" id="dlg7"><div class="box">
  <h2>一句话召集（squad）</h2>
  <p class="empty">按 plan.json 建单、派人、分轮并行跑完再汇总。这会真的调用执行器，跑起来可能十几分钟，跑完在下面回显。</p>
  <label>plan.json 绝对路径</label><input id="qPlan" placeholder="D:\...\plan.json" autocomplete="off">
  <label>项目（留空则用 plan 里的 project）</label><input id="qProj" placeholder="LOCAL" autocomplete="off">
  <label style="display:flex;align-items:center;gap:6px"><input type="checkbox" id="qVerify" style="width:auto"> 每单跑完顺手 verify</label>
  <div class="out hidden" id="qOut" style="max-height:260px;overflow:auto"></div>
  <div class="row"><button class="btn ghost" id="qCancel">取消</button><button class="btn" id="qGo">开跑</button></div>
</div></div>
<div class="dlg" id="dlg8"><div class="box">
  <h2>阶段目标 <span class="empty" id="gHead"></span></h2>
  <p class="empty">reported 只是交了，done 要人核。当前目标：</p>
  <pre id="gList" class="out" style="max-height:180px;overflow:auto;white-space:pre-wrap"></pre>
  <label>动作</label>
  <select id="gAct"><option value="list">看当前目标</option><option value="create">新建阶段</option><option value="start">开跑</option><option value="report">报交</option><option value="done">核完</option><option value="rework">打回</option></select>
  <label>目标编号（list/create 之外必填，如 G-LOCAL-01）</label><input id="gId" placeholder="G-LOCAL-01" autocomplete="off">
  <label>阶段名</label><input id="gName" placeholder="例：首页上线" autocomplete="off">
  <label>一句可观察的验收标准</label><input id="gAcc" placeholder="例：首页能打开且不含价格数字" autocomplete="off">
  <label>关联工单（逗号或空格分开）</label><input id="gTasks" placeholder="GULI-LOCAL-006 GULI-LOCAL-007" autocomplete="off">
  <label>证据（report 必填：文件路径或一句可核验的事实）</label><input id="gEv" placeholder="D:\...\index.html 已上线" autocomplete="off">
  <div class="out hidden" id="gOut"></div>
  <div class="row"><button class="btn ghost" id="gCancel">关闭</button><button class="btn" id="gGo">执行</button></div>
</div></div>
<div class="dlg" id="dlg9"><div class="box">
  <h2>执行前快照 <span class="empty" id="bHead"></span></h2>
  <p class="empty">开跑之前拍一张仓库现状（文件清单 + 哈希）存进这单的证据目录；同一 attempt 已有快照时，勾「覆盖」才会重拍。</p>
  <label>范围目录（一行一个，相对仓库；留空用默认 docs/data/sites/scripts）</label>
  <textarea id="bDirs" spellcheck="false" style="min-height:64px" placeholder="docs&#10;sites"></textarea>
  <label style="display:flex;align-items:center;gap:6px"><input type="checkbox" id="bForce" style="width:auto"> 覆盖已有快照</label>
  <div class="out hidden" id="bOut" style="max-height:200px;overflow:auto"></div>
  <div class="row"><button class="btn ghost" id="bCancel">关闭</button>
    <button class="btn ghost" id="bDiff">比对现状</button>
    <button class="btn" id="bGo">拍快照</button></div>
</div></div>
<div class="dlg" id="dlg10"><div class="box">
  <h2>重定交付清单 <span class="empty" id="dvHead"></span></h2>
  <p class="empty">只从这单已登记的产物里挑：留下的才算交付物，其余归为过程件（执行器回执、prompt 这类）。只有 COMPLETED / VERIFIED 能改。</p>
  <label>要保留的交付物（一行一个，写文件名或完整路径）</label>
  <textarea id="dvFiles" spellcheck="false" style="min-height:80px"></textarea>
  <label>理由（进账本，必填）</label>
  <input id="dvReason" placeholder="例：只留 index.html 与 llms.txt，回执属过程件" autocomplete="off">
  <div class="out hidden" id="dvOut" style="max-height:180px;overflow:auto"></div>
  <div class="row"><button class="btn ghost" id="dvCancel">取消</button><button class="btn" id="dvGo">改清单</button></div>
</div></div>
<div class="dlg" id="dlg11"><div class="box">
  <h2>检索证据与文档</h2>
  <p class="empty">搜的是仓库里的证据、文档与台账全文（中文不分词，按片段匹配）。找“这句话在哪张单的哪份文件里”用它。</p>
  <label>关键词（至少 2 个字）</label>
  <input id="seQ" placeholder="例：地头价" autocomplete="off">
  <label>最多几条</label>
  <select id="seN"><option>8</option><option>15</option><option>30</option></select>
  <div class="out hidden" id="seOut" style="max-height:300px;overflow:auto;white-space:pre-wrap"></div>
  <div class="row"><button class="btn ghost" id="seCancel">关闭</button><button class="btn" id="seGo">检索</button></div>
</div></div>
<div class="dlg" id="dlg12"><div class="box">
  <h2>环境自检</h2>
  <p class="empty">检查路径、库、证据根、执行器配置。怀疑哪里不对先跑这个。</p>
  <div class="out hidden" id="dcOut" style="max-height:320px;overflow:auto;white-space:pre-wrap"></div>
  <div class="row"><button class="btn ghost" id="dcCancel">关闭</button><button class="btn" id="dcGo">重跑</button></div>
</div></div>
<script>
let DATA = __DATA__;
let cur = (new URLSearchParams(location.search).get("p") || DATA.projects[0]?.id), sel = (DATA.projects.find(x=>x.id===cur)?.tasks?.[0]?.task_id ?? null), view = (new URLSearchParams(location.search).get("view") || "system");
const el = id => document.getElementById(id);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const proj = () => DATA.projects.find(p => p.id === cur) || DATA.projects[0];
const STAGE_NAME = ["访谈","需求 PRD","需求确认","拆单","执行","验收","签收"];
const STATUS_CN_JS = {PENDING:"待派",ASSIGNED:"已派",ACCEPTED:"已接",RUNNING:"执行中",
  COMPLETED:"待验收",VERIFIED:"已验证",OWNER_APPROVED:"已签收",FAILED:"失败",
  BLOCKED:"阻塞",CANCELLED:"已取消"};

// —— 写入口：三个按钮，全部转调 taskctl，前端不做状态判断 ——
const KIND_CN_FE = {biz:"业务在产", pending:"待启动", test:"测试与演示"};
let railFold = {test:true};   // 测试与演示默认折叠，点标题展开
const TOKEN = "__TOKEN__";
async function api(path, body){
  try{
    const r = await fetch(path,{method:"POST",headers:{"Content-Type":"application/json","X-Guli-Token":TOKEN},
      body:JSON.stringify(body)});
    let j; try{ j = await r.json(); }catch(e){ j = {ok:false,out:"HTTP "+r.status+"（返回不是 JSON）"}; }
    return j;
  }catch(e){ return {ok:false, out:"请求失败："+e.message}; }
}
const PRD_SKEL = `# 项目名

## 目标

一句话说清要解决什么问题，写给谁知道。

## 受众

谁用、在什么场景用、有多少人。

## 交付清单

- 交付物 1
- 交付物 2

## 语言与地区

简体中文；地区范围写清。

## 不做

- 这一版明确不做什么

## 验收标准

- 可机器判定：文件在哪、字段有几项、字符数多少

## 素材与联系方式

事实从哪来；电话、地址等未确认的一律标待补。

## 上线与维护

部署在哪、谁维护、多久巡查一次。
`;
function dlgOpen(){
  el("dlg").classList.add("on");
  el("npOut").classList.add("hidden");
  if(!el("npText").value) el("npText").value = PRD_SKEL;
  el("npId").focus();
}
function dlgClose(){ el("dlg").classList.remove("on"); }
async function dlgSubmit(){
  const out = el("npOut"); out.classList.remove("hidden"); out.textContent = "写入中…";
  const j = await api("/api/project",{project:el("npId").value.trim(), text:el("npText").value});
  out.textContent = j.out || (j.ok ? "已写入" : "失败");
  if(j.ok){ const pid = el("npId").value.trim(); dlgClose(); cur = pid; sel = null; await refresh(); }
}
async function confirmPrd(pid){
  if(!confirm("确认 "+pid+" 最新一版 PRD？确认人记 qingchun，确认后才可以建单。")) return;
  const j = await api("/api/confirm",{project:pid});
  alert(j.out || (j.ok ? "已确认" : "失败"));
  if(j.ok) await refresh();
}
async function signOff(tid){
  if(!confirm("签收 "+tid+"？签收人记 qingchun，签完这单进入已签收。")) return;
  const j = await api("/api/approve",{task:tid});
  alert(j.out || (j.ok ? "已签收" : "失败"));
  if(j.ok) await refresh();
}
async function refresh(){
  try{
    const r = await fetch("/api/data",{cache:"no-store"});
    if(!r.ok) throw new Error("HTTP "+r.status);
    DATA = await r.json();
    if(!DATA.projects.some(x=>x.id===cur)) cur = DATA.projects[0] && DATA.projects[0].id;
    const ts = (proj()||{}).tasks || [];
    if(!ts.some(t=>t.task_id===sel)) sel = ts.length ? ts[0].task_id : null;
    draw();
  }catch(e){ location.reload(); }
}
let signPick = new Set();
async function signBatch(){
  const ids = [...signPick];
  if(!ids.length){ alert("先勾选要签的单"); return; }
  if(!confirm("签收 "+ids.length+" 单？\n"+ids.join("\n")+"\n\n签收人记 qingchun，签完不可撤回。")) return;
  const box = document.getElementById("pkOut");
  if(box) box.textContent = "签收中 0/"+ids.length+" …";
  let ok = 0; const fail = [];
  for(let i=0;i<ids.length;i++){
    const j = await api("/api/approve",{task:ids[i]});
    if(j.ok) ok++; else fail.push(ids[i]+"："+(j.out||"失败"));
    if(box) box.textContent = "签收中 "+(i+1)+"/"+ids.length+" … 成 "+ok+" 败 "+fail.length;
  }
  alert("已签 "+ok+" 单"+(fail.length?("；失败 "+fail.length+" 单\n"+fail.join("\n")):""));
  signPick.clear();
  await refresh();
}
el("np").onclick = dlgOpen;
el("rf").onclick = refresh;
el("hSearch").onclick = openSearch;
el("hDoctor").onclick = openDoctor;
el("npCancel").onclick = dlgClose;
el("npGo").onclick = dlgSubmit;
el("dlg").onclick = e=>{ if(e.target === el("dlg")) dlgClose(); };

// —— 拆单：草稿与转正是同一条路，只差最后一步 promote ——
function draftOpen(){
  const p = proj();
  el("dlg2").classList.add("on");
  el("dOut").classList.add("hidden");
  el("dId").value = "";
  el("dId").disabled = false;
  el("dDel").style.display = "none";
  el("dTitle").value = "";
  el("dCrit").value = "";
  el("dChk").value = "";
  el("dReview").checked = false;
  el("dUnit").innerHTML = `<option value="">不挂</option>` +
    (p.units||[]).map(u=>`<option value="${esc(u.unit_id)}">${esc(u.unit_id)} ${esc(u.name)}</option>`).join("");
  el("dId").placeholder = (p.id || "GULI") + "-001";
  el("dOut").textContent = "项目：" + (p.id||"") + "　确认的 PRD：" + (p.prd_confirm ? "v"+p.prd_confirm.version : "无（建单会被拦）");
  el("dOut").classList.remove("hidden");
  el("dTitle").focus();
}
function draftEdit(tid){
  const p = proj(), d = (p.drafts||[]).find(x=>x.task_id===tid);
  draftOpen();
  if(!d) return;
  el("dId").value = d.task_id;
  el("dId").disabled = true;
  el("dTitle").value = d.title || "";
  el("dCrit").value = (d.criteria||[]).join("\n");
  el("dChk").value = (d.checks||[]).map(c=>typeof c==="string"?c:JSON.stringify(c)).join("\n");
  el("dType").value = d.type || "content";
  el("dExec").value = d.executor || "dsh-agent";
  el("dUnit").value = d.unit || "";
  el("dReview").checked = !!d.review;
  el("dDel").style.display = "";
  el("dDel").onclick = ()=>{ draftClose(); dropDraft(p.id, d.task_id); };
  el("dOut").textContent = d.need
    ? "这条草稿的验收标准还空着：补上一行一条，再点「存并转正」。"
    : "验收标准 " + (d.criteria||[]).length + " 条，可以直接转正。";
  el("dCrit").focus();
}
function draftClose(){ el("dlg2").classList.remove("on"); }
function draftBody(){
  return {project:proj().id, task_id:el("dId").value.trim(), title:el("dTitle").value.trim(),
    criteria:el("dCrit").value.split("\n").map(s=>s.trim()).filter(Boolean),
    checks:el("dChk").value.split("\n").map(s=>s.trim()).filter(Boolean),
    type:el("dType").value, executor:el("dExec").value, unit:el("dUnit").value,
    review:el("dReview").checked};
}
async function draftSubmit(promote){
  const out = el("dOut"); out.classList.remove("hidden"); out.textContent = promote ? "转正中…" : "存草稿…";
  const j = await api(promote ? "/api/task" : "/api/draft", draftBody());
  out.textContent = j.out || (j.ok ? "已完成" : "失败");
  if(j.ok) setTimeout(()=>location.reload(), 1600);
}
async function dropDraft(pid, tid){
  if(!confirm("删掉草稿 "+tid+"？只删草稿，不碰任何正式工单。")) return;
  const j = await api("/api/drop",{project:pid, task_id:tid});
  alert(j.out || (j.ok ? "已删" : "失败"));
  if(j.ok) location.reload();
}
el("nd").onclick = draftOpen;
el("dCancel").onclick = draftClose;
el("dSave").onclick = ()=>draftSubmit(false);
el("dGo").onclick = ()=>draftSubmit(true);
el("dlg2").onclick = e=>{ if(e.target === el("dlg2")) draftClose(); };

// —— 派单与开跑：派单只到「已派」，开跑单独一个键 ——
let assignFor = null;
function assignOpen(tid){
  const t = (proj().tasks||[]).find(x=>x.task_id===tid);
  assignFor = tid;
  el("dlg3").classList.add("on");
  el("aOut").classList.add("hidden");
  el("aHead").textContent = tid + "：" + ((t&&t.title)||"");
  el("aAgent").value = "执行01";
  el("aExec").value = (t && t.executor) || "dsh-agent";
}
function assignClose(){ el("dlg3").classList.remove("on"); }
async function assignGo(){
  const out = el("aOut"); out.classList.remove("hidden"); out.textContent = "派单中…";
  const j = await api("/api/assign",{task:assignFor, agent:el("aAgent").value.trim(), executor:el("aExec").value});
  out.textContent = j.out || (j.ok ? "已派" : "失败");
  if(j.ok) setTimeout(()=>location.reload(), 1200);
}
async function runTask(tid){
  if(!confirm("开跑 "+tid+"？会真的把活发给执行器，可能要几十秒。")) return;
  el("node").insertAdjacentHTML("beforeend", `<div class="ev" id="runOut"><b>开跑中…</b><br>等执行器回执</div>`);
  const j = await api("/api/run",{task:tid});
  const box = el("runOut");
  if(box) box.innerHTML = `<b>${j.ok?"已跑完":"没跑成"}</b><br>` + esc((j.out||"").slice(0,900)).replace(/\n/g,"<br>");
  if(j.ok) setTimeout(()=>location.reload(), 2500);
}
el("aCancel").onclick = assignClose;
el("aGo").onclick = assignGo;
el("dlg3").onclick = e=>{ if(e.target === el("dlg3")) assignClose(); };

// —— 结单 / 验收：都是机器动作，成了才动状态 ——
async function simpleAct(kind, tid){
  const map = {complete:["结单","/api/complete","没通过"], verify:["验收","/api/verify","没通过"],
               review:["复审","/api/review","REJECT"], retry:["重派","/api/retry","失败"],
               cancel:["取消","/api/cancel","失败"]};
  const [label, url, badWord] = map[kind] || ["操作","/api/verify","失败"];
  if(!confirm(label+" "+tid+"？")) return;
  el("node").insertAdjacentHTML("beforeend", `<div class="ev" id="vOut"><b>${label}中…</b></div>`);
  const j = await api(url, {task:tid});
  const box = el("vOut");
  if(box) box.innerHTML = `<b>${j.ok?label+"完成":label+badWord}</b><br>` + esc((j.out||"").slice(0,1200)).replace(/\n/g,"<br>");
  if(j.ok) setTimeout(()=>refresh(), 1200);
}

function stallBox(){
  const box=el("stall");
  if(!box.hidden){ box.hidden=true; return; }
  const rows=DATA.todo.filter(x=>x.kind==="停滞待查");
  box.innerHTML = `<h4>停滞待查 ${rows.length} 单 · 执行中无回执</h4>` +
    (rows.map(r=>`<button class="sb" data-t="${esc(r.id)}"><b>${esc(r.id)}</b> ${esc(r.text||"")}</button>`).join("")
     || `<div class="sb" style="cursor:default">没有停滞的单</div>`) +
    `<div style="margin-top:8px;font-size:11px;color:#8b98a9">点单号跳过去，单卡上有「取消」；确认没在跑再取消。</div>`;
  box.hidden=false;
  box.onclick = e=>{
    const b=e.target.closest("button[data-t]"); if(!b) return;
    const tid=b.dataset.t;
    const p=DATA.projects.find(x=>(x.tasks||[]).some(t=>t.task_id===tid));
    if(p){ cur=p.id; sel=tid; box.hidden=true; goView("proj"); }
  };
}
async function failOpen(tid){
  const k = prompt("把 "+tid+" 标失败。\nkind 填 content（活干错了，要退回重写）或 provider（通道坏了，换通道重跑）：","provider");
  if(!k) return;
  const kind = k.trim().toLowerCase();
  if(kind!=="content" && kind!=="provider"){ alert("kind 只能填 content 或 provider"); return; }
  const note = prompt("一句原因（可留空）：","") || "";
  const j = await api("/api/fail",{task:tid, kind, note});
  alert(j.out || (j.ok ? "已标失败" : "失败"));
  if(j.ok) refresh();
}
async function askOwner(tid){
  if(!confirm("给 "+tid+" 开一张 Owner 审批单？48 小时内有效，过期作废。")) return;
  const note = prompt("留一句话给 Owner（可留空）：","") || "";
  const j = await api("/api/reqappr",{task:tid, ttl_hours:48, note});
  alert(j.out || (j.ok ? "已开审批单" : "失败"));
  if(j.ok) refresh();
}
async function unitAdd(){
  const p = proj();
  const uid = prompt("新单元编号（如 02A）：","");
  if(!uid) return;
  const name = prompt("单元名称：","");
  if(!name) return;
  const parent = prompt("父单元编号（顶层就留空）：","") || "";
  const j = await api("/api/unit",{project:p.id, add:uid.trim(), name:name.trim(), parent:parent.trim()});
  alert(j.out || (j.ok ? "已建单元" : "失败"));
  if(j.ok) refresh();
}
async function unitBind(uid){
  const p = proj();
  const free = (p.tasks||[]).filter(t=>!t.unit_id).map(t=>t.task_id);
  const v = prompt("把哪些单挂到单元 "+uid+"？多个单号用逗号或空格分开。\n本项目未挂单元的："+(free.slice(0,20).join(" ")||"（都挂过了）"), free[0]||"");
  if(!v) return;
  const tasks = v.split(/[,\s]+/).map(s=>s.trim()).filter(Boolean);
  if(!tasks.length) return;
  const j = await api("/api/unit",{project:p.id, bind:uid, tasks});
  alert(j.out || (j.ok ? "已挂" : "失败"));
  if(j.ok) refresh();
}
async function unitRm(uid){
  if(!confirm("删单元 "+uid+"？下面还挂着单会被拒绝，先把单挂走。")) return;
  const j = await api("/api/unit",{project:proj().id, rm:uid});
  alert(j.out || (j.ok ? "已删" : "失败"));
  if(j.ok) refresh();
}
let sealFor = null, attachFor = null;
function openSeal(tid){
  sealFor = tid;
  el("sHead").textContent = tid;
  el("sSrc").value = ""; el("sDst").value = ""; el("sPrev").value = "";
  el("sReason").value = ""; el("sReg").checked = false; el("sWaive").checked = false;
  el("sOut").classList.add("hidden");
  el("dlg4").classList.add("on");
}
async function sealGo(){
  const out = el("sOut"); out.classList.remove("hidden"); out.textContent = "定版中…";
  const j = await api("/api/seal", {task:sealFor, src:el("sSrc").value.trim(), dst:el("sDst").value.trim(),
    prev:el("sPrev").value.trim(), reason:el("sReason").value.trim(),
    waive:el("sWaive").checked, register:el("sReg").checked});
  out.textContent = j.out || (j.ok ? "已定版" : "失败");
  if(j.ok) setTimeout(()=>{ el("dlg4").classList.remove("on"); refresh(); }, 1200);
}
function openAttach(tid){
  attachFor = tid;
  el("tHead").textContent = tid;
  el("tFiles").value = ""; el("tNote").value = ""; el("tAppend").checked = false;
  el("tOut").classList.add("hidden");
  el("dlg5").classList.add("on");
}
async function attachGo(){
  const out = el("tOut"); out.classList.remove("hidden"); out.textContent = "补档中…";
  const files = el("tFiles").value.split("\n").map(s=>s.trim()).filter(Boolean);
  if(!files.length){ out.textContent = "至少填一个成品文件"; return; }
  const j = await api("/api/attach", {task:attachFor, files, note:el("tNote").value.trim(),
    append:el("tAppend").checked});
  out.textContent = j.out || (j.ok ? "已补档" : "失败");
  if(j.ok) setTimeout(()=>{ el("dlg5").classList.remove("on"); refresh(); }, 1200);
}
function openAdopt(){
  el("adId").value = ""; el("adProj").value = proj().id; el("adTitle").value = "";
  el("adAtt").value = ""; el("adEv").value = ""; el("adOuts").value = ""; el("adCrit").value = "";
  el("adMsg").classList.add("hidden");
  el("dlg6").classList.add("on");
}
async function adoptGo(){
  const out = el("adMsg"); out.classList.remove("hidden"); out.textContent = "登记中…";
  const j = await api("/api/adopt", {task_id:el("adId").value.trim(), project:el("adProj").value.trim(),
    title:el("adTitle").value.trim(), agent:el("adAgent").value.trim(), type:el("adType").value,
    executor:el("adExec").value, attempt:el("adAtt").value.trim(), evidence:el("adEv").value.trim(),
    status:el("adStatus").value,
    outputs:el("adOuts").value.split("\n").map(s=>s.trim()).filter(Boolean),
    criteria:el("adCrit").value.split("\n").map(s=>s.trim()).filter(Boolean)});
  out.textContent = j.out || (j.ok ? "已登记" : "失败");
  if(j.ok) setTimeout(()=>{ el("dlg6").classList.remove("on"); refresh(); }, 1500);
}
function openSquad(){
  el("qPlan").value = ""; el("qProj").value = proj().id; el("qVerify").checked = false;
  el("qOut").classList.add("hidden");
  el("dlg7").classList.add("on");
}
async function squadGo(){
  const out = el("qOut"); out.classList.remove("hidden"); out.textContent = "召集开跑…（可能十几分钟）";
  const j = await api("/api/squad", {plan:el("qPlan").value.trim(), project:el("qProj").value.trim(),
    verify:el("qVerify").checked});
  out.textContent = (j.ok ? "跑完了\n" : "没跑通\n") + (j.out || "");
  if(j.ok) refresh();
}
async function goalOpen(){
  el("gHead").textContent = proj().id;
  el("dlg8").classList.add("on");
  await goalLoad();
}
async function goalLoad(){
  el("gList").textContent = "读取中…";
  const j = await api("/api/goal", {action:"list", project:proj().id});
  el("gList").textContent = j.out || "(没有阶段目标)";
}
async function goalGo(){
  const out = el("gOut"); out.classList.remove("hidden");
  const act = el("gAct").value;
  out.textContent = "执行中…";
  const j = await api("/api/goal", {action:act, project:proj().id, goal:el("gId").value.trim(),
    name:el("gName").value.trim(), acceptance:el("gAcc").value.trim(),
    tasks:el("gTasks").value.split(/[,\s]+/).map(s=>s.trim()).filter(Boolean),
    evidence:el("gEv").value.trim()});
  out.textContent = j.out || (j.ok ? "完成" : "失败");
  if(j.ok) goalLoad();
}
el("sCancel").onclick = ()=>el("dlg4").classList.remove("on");
el("sGo").onclick = sealGo;
el("tCancel").onclick = ()=>el("dlg5").classList.remove("on");
el("tGo").onclick = attachGo;
el("adCancel").onclick = ()=>el("dlg6").classList.remove("on");
el("adGo").onclick = adoptGo;
el("qCancel").onclick = ()=>el("dlg7").classList.remove("on");
el("qGo").onclick = squadGo;
el("gCancel").onclick = ()=>el("dlg8").classList.remove("on");
el("gGo").onclick = goalGo;
let baseFor = null, dvFor = null;
function openBase(tid){
  baseFor = tid;
  el("bHead").textContent = tid;
  el("bDirs").value = ""; el("bForce").checked = false;
  el("bOut").classList.add("hidden");
  el("dlg9").classList.add("on");
}
async function baseGo(kind){
  const out = el("bOut"); out.classList.remove("hidden");
  out.textContent = kind === "diff" ? "比对中…" : "拍照中…";
  const j = await api(kind === "diff" ? "/api/bdiff" : "/api/baseline", {
    task:baseFor,
    dirs:el("bDirs").value.split("\n").map(s=>s.trim()).filter(Boolean),
    force:el("bForce").checked});
  out.textContent = j.out || (j.ok ? "完成" : "失败");
  if(j.ok && kind !== "diff") refresh();
}
function openDeliver(tid){
  const t = (proj().tasks||[]).find(x=>x.task_id===tid) || {};
  dvFor = tid;
  el("dvHead").textContent = tid;
  el("dvFiles").value = ""; el("dvReason").value = "";
  el("dvOut").classList.remove("hidden");
  el("dvOut").textContent = "已登记产物会随验收显示在证据页；这里填要保留的那几个文件名。";
  el("dlg10").classList.add("on");
}
async function deliverGo(){
  const out = el("dvOut");
  out.textContent = "改清单中…";
  const j = await api("/api/deliver", {task:dvFor,
    files:el("dvFiles").value.split("\n").map(s=>s.trim()).filter(Boolean),
    reason:el("dvReason").value.trim()});
  out.textContent = j.out || (j.ok ? "已改" : "失败");
  if(j.ok) setTimeout(()=>{ el("dlg10").classList.remove("on"); refresh(); }, 1200);
}
function openSearch(){
  el("seOut").classList.add("hidden");
  el("dlg11").classList.add("on");
  el("seQ").focus();
}
async function searchGo(){
  const out = el("seOut"); out.classList.remove("hidden");
  out.textContent = "检索中…（第一次会建索引，可能几十秒）";
  const j = await api("/api/search", {query:el("seQ").value.trim(), limit:el("seN").value});
  out.textContent = j.out || (j.ok ? "没有命中" : "失败");
}
async function doctorGo(){
  const out = el("dcOut"); out.classList.remove("hidden");
  out.textContent = "自检中…";
  const j = await api("/api/doctor", {});
  out.textContent = j.out || (j.ok ? "完成" : "失败");
}
function openDoctor(){ el("dlg12").classList.add("on"); doctorGo(); }
el("bCancel").onclick = ()=>el("dlg9").classList.remove("on");
el("bGo").onclick = ()=>baseGo("base");
el("bDiff").onclick = ()=>baseGo("diff");
el("dvCancel").onclick = ()=>el("dlg10").classList.remove("on");
el("dvGo").onclick = deliverGo;
el("seCancel").onclick = ()=>el("dlg11").classList.remove("on");
el("seGo").onclick = searchGo;
el("dcCancel").onclick = ()=>el("dlg12").classList.remove("on");
el("dcGo").onclick = doctorGo;
function stages(){
  const p = proj(); if(!p) return;
  el("stages").innerHTML = p.stage.map((s,i)=>{
    const cls = s === true ? "on" : s === "wait" ? "wait" : "";
    return `<span class="st ${cls}"><b>${i+1}</b>${STAGE_NAME[i]}</span>`;
  }).join("");
  const c = p.counts, sum = k => (c[k]||0);
  el("kpis").innerHTML =
    `<span>单 <b>${p.total}</b></span><span>执行中 <b>${sum("RUNNING")+sum("COMPLETED")}</b></span>`+
    `<span>已验收 <b>${sum("VERIFIED")}</b></span><span>已签收 <b>${sum("OWNER_APPROVED")}</b></span>`+
    `<span>失败 <b>${sum("FAILED")}</b></span>`;
}
function rail(){
  const groups = {};
  DATA.projects.forEach(p=>{ (groups[p.kind||"biz"] = groups[p.kind||"biz"] || []).push(p); });
  const order = ["biz","pending","test"];
  el("plist").innerHTML = order.filter(k=>groups[k]).map(k=>{
    const list = groups[k];
    const total = list.reduce((n,p)=>n+p.total,0);
    const open = k!=="test" || !railFold.test;
    return `<div class="khead" data-kk="${k}"><span>${esc(KIND_CN_FE[k]||k)} ${list.length}</span>`+
      `<em>${total} 单 ${open?"▾":"▸"}</em></div>`+
      (open ? list.map(p=>{
        const done = (p.counts.VERIFIED||0)+(p.counts.OWNER_APPROVED||0);
        return `<button class="pbtn" data-p="${esc(p.id)}" aria-pressed="${p.id===cur}"><b>${esc(p.name)}</b>`+
          `<span>${p.total} 单 · 收口 ${done} · ${p.prd?"有 PRD":"无 PRD"}</span></button>`;
      }).join("") : "");
  }).join("");
  const p = proj();
  const ds = p.drafts || [];
  const dhtml = ds.length
    ? `<div class="lbl" style="margin-top:10px">拆单草稿 ${ds.length} · 待补 ${ds.filter(d=>d.need).length}</div>` +
      ds.map(d=>`<button class="nbtn" data-draft="${esc(d.task_id)}" aria-pressed="false" title="点开补验收标准再转正">`+
        `<span class="pill ${d.need?"w":"g"}">${d.need?"待补":"可转正"}</span><b>${esc(d.task_id)} ${esc(d.title||"")}</b></button>`).join("")
    : "";
  el("nlist").innerHTML = ((p.tasks||[]).map(t=>
    `<button class="nbtn" data-n="${esc(t.task_id)}" aria-pressed="${sel===t.task_id}">`+
    `<span class="dot ${esc(t.execution_status)}"></span><b>${esc(t.task_id)} ${esc(t.title||"")}</b></button>`
  ).join("") || `<p class="empty">该项目台账里 0 单，只有需求层。</p>`) + dhtml;
}
function nodeCard(){
  const p = proj(); const t = p.tasks.find(x=>x.task_id===sel);
  if(sel && sel.startsWith("u:")){
    const uid=sel.slice(2); const u=(p.units||[]).find(x=>x.unit_id===uid);
    if(u){
      el("node").innerHTML = `<div class="card"><h3>单元 ${esc(u.unit_id)} <span class="pill ${u.state==="已完成"?"g":u.state==="有问题"?"b":u.state==="进行中"?"":"w"}">${esc(u.state)}</span></h3>`+
        `<div class="kv"><i>名称</i><span>${esc(u.name)}</span>`+
        `<i>父级</i><span>${esc(u.parent||"—")}</span>`+
        `<i>工单</i><span>${u.tasks.length} 单 · 已验 ${u.done}</span>`+
        `<i>编号</i><span class="mono">${esc(p.id)}/${esc(u.unit_id)}</span></div>`+
        `<div class="row" style="display:flex;gap:6px;margin-top:8px">`+
          `<button class="btn mini" onclick="unitBind('${esc(u.unit_id)}')">挂单</button>`+
          `<button class="btn mini" onclick="unitRm('${esc(u.unit_id)}')" style="color:#e08a8a">删单元</button>`+
        `</div></div>`;
      el("events").innerHTML = u.tasks.length
        ? u.tasks.map(tid=>{const x=p.tasks.find(y=>y.task_id===tid)||{};
            return `<div class="ev"><b>${esc(tid)}</b> <small>${esc(x.updated_at||"")}</small><br>${esc(x.title||"")} · ${esc(STATUS_CN_JS[x.execution_status]||x.execution_status||"")}</div>`;}).join("")
        : `<p class="empty">该单元还没有工单。</p>`;
      return;
    }
  }
  if(t){
    const st = t.execution_status;
    const canAssign = ["PENDING","FAILED","BLOCKED"].includes(st);
    const canRun = ["ASSIGNED","ACCEPTED"].includes(st);
    const canVerify = st === "COMPLETED";
    const canComplete = st === "RUNNING";
    const canSign = st === "VERIFIED" && (t.weight || "standard") !== "light";
    const canReview = st === "COMPLETED" && t.review_required && t.review_verdict !== "PASS";
    const canRetry = ["FAILED","BLOCKED"].includes(st);
    const canFail = ["ASSIGNED","ACCEPTED","RUNNING"].includes(st);
    const canAsk = ["COMPLETED","VERIFIED"].includes(st);
    const canBase = ["PENDING","ASSIGNED","ACCEPTED","RUNNING"].includes(st);
    const canDeliver = ["COMPLETED","VERIFIED"].includes(st);
    const terminal = ["OWNER_APPROVED","CANCELLED"].includes(st);
    const acts = (canAssign ? `<button class="btn mini" onclick="assignOpen('${esc(t.task_id)}')">派单</button>` : "")+
                 (canRun ? `<button class="btn mini" onclick="runTask('${esc(t.task_id)}')">开跑</button>` : "")+
                 (canComplete ? `<button class="btn mini" onclick="simpleAct('complete','${esc(t.task_id)}')">结单</button>` : "")+
                 (canReview ? `<button class="btn mini" onclick="simpleAct('review','${esc(t.task_id)}')">复审</button>` : "")+
                 (canVerify ? `<button class="btn mini" onclick="simpleAct('verify','${esc(t.task_id)}')">验收</button>` : "")+
                 (canSign ? `<button class="btn mini" onclick="signOff('${esc(t.task_id)}')">签收</button>` : "")+
                 (canRetry ? `<button class="btn mini" onclick="simpleAct('retry','${esc(t.task_id)}')">重派</button>` : "")+
                 (canFail ? `<button class="btn mini" onclick="failOpen('${esc(t.task_id)}')">挂起失败</button>` : "")+
                 (canAsk ? `<button class="btn mini" onclick="askOwner('${esc(t.task_id)}')">问 Owner</button>` : "")+
                 `<button class="btn mini" onclick="openSeal('${esc(t.task_id)}')">定版</button>`+
                 `<button class="btn mini" onclick="openAttach('${esc(t.task_id)}')">补档</button>`+
                 (canBase ? `<button class="btn mini" onclick="openBase('${esc(t.task_id)}')">快照</button>` : "")+
                 (canDeliver ? `<button class="btn mini" onclick="openDeliver('${esc(t.task_id)}')">交付物</button>` : "")+
                 (terminal ? "" : `<button class="btn mini" onclick="simpleAct('cancel','${esc(t.task_id)}')" style="color:#e08a8a">取消</button>`)+
                 (st === "VERIFIED" && (t.weight || "standard") === "light"
                   ? `<span class="pill" style="align-self:center">轻活单·免签</span>` : "");
    el("node").innerHTML = `<div class="card"><h3>${esc(t.task_id)} <span class="pill ${t.execution_status==="FAILED"?"b":t.execution_status==="VERIFIED"?"g":""}">${esc(t.status_cn)}</span></h3>`+
      `<div class="kv"><i>标题</i><span>${esc(t.title||"—")}</span>`+
      `<i>执行器</i><span>${esc(t.executor||"—")}</span>`+
      `<i>尝试</i><span>${t.attempts} 次 · ${esc(t.attempt_id||"—")}</span>`+
      `<i>复审</i><span>${esc(t.review_verdict||"未复审")}</span>`+
      `<i>更新</i><span>${esc(t.updated_at)}</span></div>`+
      (acts?`<div class="row" style="display:flex;gap:6px;margin-top:8px;flex-wrap:wrap">${acts}</div>`:"")+`</div>`;
    el("events").innerHTML = (t.events||[]).map(e=>
      `<div class="ev"><b>${esc(e.to_status||e.from_status||"event")}</b> <small>${esc((e.ts||"").slice(0,16))}</small><br>${esc((e.note||"").slice(0,180))}</div>`
    ).join("") || `<p class="empty">无事件记录。</p>`;
    return;
  }
  const prd = p.prd, ver = p.prd_ver, conf = p.prd_confirm;
  const pill = conf ? `<span class="pill g">已确认 v${conf.version}</span>`
    : ver ? `<span class="pill w">v${ver.version} 待确认</span>` : `<span class="pill w">未冻结</span>`;
  el("node").innerHTML = prd ? `<div class="card"><h3>需求层 ${pill}</h3>`+
    `<div class="kv"><i>文档</i><span>${esc(prd.file)}</span>`+
    `<i>项目</i><span>${esc(p.name)}</span>`+
    `<i>整包</i><span class="mono">${esc(ver?ver.bundle_hash.slice(0,12):"—")}</span>`+
    `<i>确认</i><span>${conf?esc(conf.confirmed_by+" · "+conf.confirmed_at.slice(0,16)):"未确认"}</span>`+
    `<i>工单</i><span>${p.total} 单 · 单元 ${(p.units||[]).length} 个</span></div>`+
    `<div class="row" style="display:flex;gap:6px;margin-top:8px"><button class="btn mini" onclick="unitAdd()">＋ 单元</button>`+
      `<button class="btn mini" onclick="goalOpen()">目标</button>`+
      `<button class="btn mini" onclick="openAdopt()">补单</button>`+
      `<button class="btn mini" onclick="openSquad()">召集</button></div></div>` : `<p class="empty">选一个节点。</p>`;
  el("events").innerHTML = ver ? `<div class="ev"><b>PRD v${ver.version} ${esc(ver.status)}</b> <small>${esc(ver.created_at.slice(0,16))}</small><br>${esc(ver.bundle_hash.slice(0,12))} · 冻结人 ${esc(ver.created_by)}</div>`+
    (conf?`<div class="ev"><b>需求已确认</b> <small>${esc(conf.confirmed_at.slice(0,16))}</small><br>${esc(conf.confirmed_by)} 确认 v${conf.version}${conf.note?"："+esc(conf.note):""}</div>`:`<div class="ev">待 Owner 确认后才能建单</div>`)
    : `<p class="empty">需求层还没冻结版本；冻结+确认后才允许建单。</p>`;
}

function node(cls, id, x, y, w, h, title, sub){
  return `<button class="node ${cls}" data-sel="${esc(id)}" aria-pressed="${sel===id}" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px"><b>${esc(title)}</b><small>${esc(sub)}</small></button>`;
}
function line(a,b){ // a,b = {x,y,w,h} 中心到中心
  const ax=a.x+a.w, ay=a.y+a.h/2, bx=b.x, by=b.y+b.h/2, m=(ax+bx)/2;
  return `<path d="M${ax} ${ay} C${m} ${ay} ${m} ${by} ${bx} ${by}" fill="none" stroke="#4b6273" stroke-width="1.5"/>`;
}
function viewSystem(){
  const p = proj(); let out="", paths="", y=64, H=0;
  const NW=200, NH=76, GAP=14, PER=8;
  // 左：需求层
  out += `<div class="lane" style="left:14px;top:14px">需求层 · PRD</div>`;
  const prdBox = {x:14,y:y,w:NW,h:NH};
  const ver = p.prd_ver, conf = p.prd_confirm;
  const prdTitle = p.prd ? p.prd.title : "尚无 PRD";
  const prdSub = conf ? `v${conf.version} 已确认 · ${conf.confirmed_by}`
    : ver ? `v${ver.version} 待确认 · ${ver.bundle_hash.slice(0,8)}`
    : (p.prd ? "未冻结 · 先去 prd-freeze" : "需先做访谈");
  out += node(conf?"ok l2":(p.prd?"prd l2":"wait l2"),"__prd",14,y,NW,NH,prdTitle,prdSub);
  // 中：执行层
  const tx = 14+NW+70;
  out += `<div class="lane" style="left:${tx}px;top:14px">执行层 · 工单</div>`;
  const rows = p.tasks.slice(0,PER);
  rows.forEach((t,i)=>{
    const yy = y + i*(NH+GAP);
    const cls = t.execution_status==="FAILED"?"bad l2":t.execution_status==="VERIFIED"?"ver l2":
                (t.execution_status==="RUNNING"||t.execution_status==="COMPLETED")?"run l2":
                t.execution_status==="OWNER_APPROVED"?"ok l2":"wait l2";
    const box={x:tx,y:yy,w:NW,h:NH};
    const short = "#" + (t.task_id||"").split("-").slice(-1)[0];
    out += node(cls,t.task_id,tx,yy,NW,NH,(t.title||"").trim()||t.task_id,
      short+" · "+(t.status_cn||"")+" · "+(t.executor||""));
    paths += line(prdBox, box);
    H = Math.max(H, yy+NH);
  });
  if(p.tasks.length>PER){
    out += `<button class="btn mini" onclick="goView('proof')" title="去证据页看全部工单" style="position:absolute;left:${tx}px;top:${y+PER*(NH+GAP)}px">另有 ${p.tasks.length-PER} 单 · 去证据页看全量</button>`;
    H = Math.max(H, y+PER*(NH+GAP)+30);
  }
  if(!p.tasks.length){
    out += `<div class="lane" style="left:${tx}px;top:${y+18}px;color:#8a7333">未拆单 · PRD 确认后拆</div>`;
    H = y+NH;
  }
  // 右：交付层
  const dx = tx+NW+70;
  out += `<div class="lane" style="left:${dx}px;top:14px">交付层</div>`;
  const vBox={x:dx,y:y,w:150,h:NH}, sBox={x:dx,y:y+NH+GAP*2,w:150,h:NH};
  const vn=(p.counts.VERIFIED||0), an=(p.counts.OWNER_APPROVED||0);
  out += node(vn?"ver":"wait","__verify",vBox.x,vBox.y,150,NH,"验收",vn+" 单已过 · 待复审确认");
  out += node(an?"ok":"wait","__sign",sBox.x,sBox.y,150,NH,"签收",an+" 单已签 · 冻结整包");
  paths += line(prdBox,vBox)+line(vBox,sBox);
  H = Math.max(H, sBox.y+NH);
  return {html:out, paths, w: Math.min(880, dx+150+30), h:H+40};
}
function viewUnit(){
  const p=proj(); const us=p.units||[];
  if(!us.length) return {html:`<div class="lane" style="left:16px;top:34px">还没有功能单元 → taskctl unit --project ${esc(p.id)} --draft 起草，再 --add 定名</div>`,paths:"",w:940,h:110};
  const NW=200,NH=54,SW=150,SH=54,GAP=12,PER=4;
  const done=us.filter(u=>u.state==="已完成").length, doing=us.filter(u=>u.state==="进行中"||u.state==="有问题").length;
  let out=`<div class="lane" style="left:16px;top:14px">功能单元 ${us.length}</div>`;
  out += `<div class="lane" style="left:${16+NW+40}px;top:14px">挂在单元下的工单（状态由台账推）</div>`;
  let paths="", y=46;
  us.forEach(u=>{
    const rowsN=Math.max(1,Math.ceil(u.tasks.length/PER));
    const h=rowsN*(SH+GAP)-GAP;
    const cls=u.state==="已完成"?"ok":u.state==="进行中"?"run":u.state==="有问题"?"bad":u.state==="待开跑"?"prd":"wait";
    out += `<button class="node ${cls}" data-sel="u:${esc(u.unit_id)}" aria-pressed="${sel==="u:"+u.unit_id}" style="left:16px;top:${y}px;width:${NW}px;height:${Math.max(NH,h)}px"><b>${esc(u.unit_id)} ${esc(u.name)}</b><small>${esc(u.state)} · ${u.tasks.length} 单 · 已验 ${u.done}</small></button>`;
    const bx=16+NW+40;
    u.tasks.forEach((tid,i)=>{
      const t=p.tasks.find(x=>x.task_id===tid)||{};
      const tx=bx+(i%PER)*(SW+GAP), ty=y+Math.floor(i/PER)*(SH+GAP);
      const tcls=t.execution_status==="FAILED"?"bad":(t.execution_status==="VERIFIED"||t.execution_status==="OWNER_APPROVED")?"ver":(t.execution_status==="RUNNING"||t.execution_status==="COMPLETED")?"run":"wait";
      out += node(tcls,tid,tx,ty,SW,SH,tid.replace(/^GULI-[A-Z]+-/,""),
        (STATUS_CN_JS[t.execution_status]||"")+" · "+(t.executor||""));
      paths += line({x:16,y:y,w:NW,h:Math.max(NH,h)},{x:tx,y:ty,w:SW,h:SH});
    });
    y += Math.max(NH,h) + 24;
  });
  return {html:out,paths,w:16+NW+40+PER*(SW+GAP)+12,h:y+20};
}
function viewFlow(){
  const p=proj(); const NW=128,NH=62,GAP=16; let out="",paths="",H=0;
  let prev=null;
  STAGES_STATE().forEach((s,i)=>{
    const x = 16+i*(NW+GAP), y=78;
    const cls = s===true?"ok":s==="wait"?"todo":"wait";
    out += node(cls,"__s"+i,x,y,NW,NH,(i+1)+" "+STAGE_NAME[i], s===true?"已完成":s==="wait"?"待确认":(i===3?"未拆单":"未开始"));
    if(prev) paths += line(prev,{x,y,w:NW,h:NH});
    prev={x,y,w:NW,h:NH}; H=y+NH;
  });
  out += `<div class="lane" style="left:16px;top:20px">七段：需求 → 拆单 → 执行 → 验收 → 签收</div>`;
  const ver = p.prd_ver, conf = p.prd_confirm;
  const note = conf
    ? `需求已确认 v${conf.version}（bundle ${conf.bundle_hash.slice(0,8)}，${conf.confirmed_by}）→ 新单会自动挂这个版本`
    : (ver ? `v${ver.version} 已冻结、等你确认：taskctl prd-confirm --project ${p.id}`
           : `还没冻结 PRD：taskctl prd-freeze --project ${p.id}`);
  out += `<div class="lane" style="left:16px;top:44px;color:${conf?"#8fd7ba":"#a58a4a"};font-weight:500">${esc(note)}</div>`;
  return {html:out,paths,w:16+7*(NW+GAP),h:H+50};
}
function STAGES_STATE(){ return proj().stage; }
let proofScope = "cur";
function viewProof(){
  const p=proj();
  const all = DATA.projects.flatMap(pp=>pp.tasks.map(t=>Object.assign({},t,{_pn:pp.name})));
  const list = proofScope==="all" ? all : p.tasks;
  const isLight = t => (t.weight || "standard") === "light";
  const canSignOf = t => t.execution_status==="VERIFIED" && !isLight(t);
  const wait = all.filter(canSignOf).length;
  const pend = list.filter(canSignOf).map(t=>t.task_id);
  signPick.forEach(id=>{ if(!pend.includes(id)) signPick.delete(id); });
  const chips = `<div style="margin:0 0 10px;display:flex;gap:8px;align-items:center;flex-wrap:wrap">`+
    `<button class="btn mini" data-scope="cur" ${proofScope==="cur"?'style="border-color:#53ba9c"':""}>本项目（${p.tasks.filter(canSignOf).length} 待签）</button>`+
    `<button class="btn mini" data-scope="all" ${proofScope==="all"?'style="border-color:#53ba9c"':""}>全部项目待签（${wait}）</button>`+
    `<button class="btn mini" id="pkGo">签收所选（${signPick.size}）</button>`+
    `<span class="hint" id="pkOut">勾选多单后一次签；签完不出这一页</span></div>`;
  const rows = list.map(t=>{
    const canSign = canSignOf(t);
    return `<tr><td>${canSign?`<input type="checkbox" class="pk" data-t="${esc(t.task_id)}" ${signPick.has(t.task_id)?"checked":""}>`:""}</td>`+
    `<td>${proofScope==="all"?esc(t._pn||"")+" · ":""}${esc(t.task_id)}</td><td>${esc(t.title||"")}</td><td>${esc(t.status_cn||"")}</td>`+
    `<td>${esc(t.executor||"")}</td><td>${t.attempts}</td><td>${esc(t.review_verdict||"—")}</td>`+
    `<td class="mono">${esc((t.attempt_id||"")+" · "+(t.updated_at||"").slice(0,16))}</td>`+
    `<td>${canSign
      ? `<button class="btn mini" onclick="signOff('${esc(t.task_id)}')">签收</button>`
      : t.execution_status==="OWNER_APPROVED" ? `<span class="pill g">已签</span>`
      : t.execution_status==="VERIFIED" && isLight(t) ? `<span class="pill" title="轻活单 complete 时就已验收，不走 Owner 审批">轻活·免签</span>` : "—"}</td></tr>`;}).join("");
  return `<h2>证据 · ${esc(proofScope==="all"?"全部项目":p.name)}</h2>
   ${chips}
   <p class="empty">每条都对应台账里的 attempt 与产物哈希；只有 VERIFIED 的单给签收按钮，签名记 qingchun。</p>
   <table class="dtable"><tr><th><input type="checkbox" id="pkAll" title="全选本页可签"></th><th>单号</th><th>标题</th><th>状态</th><th>执行器</th><th>尝试</th><th>复审</th><th>最后更新</th><th>操作</th></tr>${rows||'<tr><td colspan="9">无工单</td></tr>'}</table>
   <p class="empty" style="margin-top:14px">签收后台账自动落 evidence/&lt;单&gt;/&lt;attempt&gt;/approval_bundle.json（整包 SHA-256）；命令行核对：taskctl signcheck</p>`;
}
function md(src){
  const inline = s => esc(s)
    .replace(/\*\*([^*]+)\*\*/g,"<b>$1</b>")
    .replace(/`([^`]+)`/g,"<code>$1</code>");
  const out=[]; let list=""; let cont=-1;
  const close=()=>{ if(list){ out.push("</"+list+">"); list=""; } cont=-1; };
  const push=(html, tag)=>{ out.push(html); cont = (tag==="p"||tag==="li") ? out.length-1 : -1; };
  String(src||"").split(/\r?\n/).forEach(raw=>{
    const l = raw.trim();
    if(!l){ close(); return; }
    let m;
    if((m=l.match(/^(#{1,4})\s+(.*)$/))){ close(); const n=Math.min(m[1].length+1,4); push("<h"+n+">"+inline(m[2])+"</h"+n+">","h"); }
    else if((m=l.match(/^>\s?(.*)$/))){ close(); push("<blockquote>"+inline(m[1])+"</blockquote>","q"); }
    else if((m=l.match(/^[-*]\s+(.*)$/))){ if(list!=="ul"){ close(); out.push("<ul>"); list="ul"; } push("<li>"+inline(m[1])+"</li>","li"); }
    else if((m=l.match(/^\d+[.)]\s+(.*)$/))){ if(list!=="ol"){ close(); out.push("<ol>"); list="ol"; } push("<li>"+inline(m[1])+"</li>","li"); }
    else if(cont>=0){ out[cont] = out[cont].replace(/<\/(p|li)>$/, " " + inline(l) + "</$1>"); }
    else { close(); push("<p>"+inline(l)+"</p>","p"); }
  });
  close();
  return out.join("");
}
function viewPrd(){
  const p=proj();
  if(!p.prd) return `<h2>PRD 与确认</h2><p class="empty">该项目还没有 PRD 文档。</p>`;
  const ver=p.prd_ver, conf=p.prd_confirm;
  const state = conf ? `<span class="pill g">v${conf.version} 已确认</span>`
    : ver ? `<span class="pill w">v${ver.version} 待确认</span>` : `<span class="pill w">未冻结</span>`;
  const meta = ver ? `整包 ${esc(ver.bundle_hash.slice(0,12))} · 冻结 ${esc(ver.created_at.slice(0,16))} · ${esc(ver.created_by)}`
    : "还没有冻结版本";
  const who = conf ? `确认人 ${esc(conf.confirmed_by)} · ${esc(conf.confirmed_at.slice(0,16))}${conf.note?" · "+esc(conf.note):""}`
    : "确认后才能建单（create 会拦）";
  let frozen = [];
  try { frozen = ver ? JSON.parse(ver.docs||"[]").map(d=>d.path) : []; } catch(e) { frozen = []; }
  const curDoc = "docs/projects/" + p.id + "/" + p.prd.file;
  const isFrozen = frozen.indexOf(curDoc) >= 0;
  const warn = ver && !isFrozen
    ? `<p class="empty" style="color:#e0a94a">注意：v${ver.version} 冻结的是 ${esc(frozen.join("、")||"—")}，当前正文 ${esc(p.prd.file)} 还没冻结——先 prd-freeze 出 v${ver.version+1}</p>`
    : "";
  return `<h2>PRD 与确认 · ${esc(p.name)}</h2>
    <p class="empty">文档 ${esc(p.prd.file)}　${state}　
      <button class="btn" onclick="confirmPrd('${esc(p.id)}')"${conf?" disabled":""}>${conf?"已确认":"确认需求"}</button></p>
    <p class="empty mono">${meta}</p>
    <p class="empty">${who}</p>
    ${warn}
    <div class="doc">${md(p.prd.body)}</div>`;
}
function draw(){ try{ drawInner(); }catch(e){ el("hint").textContent = "渲染出错：" + e.message; } }
function drawInner(){
  stages(); rail(); nodeCard();
  el("hint").textContent = view==="system"?"按台账节点归组，不手填状态":
    view==="unit"?"单元 "+(proj().units||[]).length+" · 已完成 "+
      (proj().units||[]).filter(u=>u.state==="已完成").length+" · 进行中 "+
      (proj().units||[]).filter(u=>u.state==="进行中"||u.state==="有问题").length:
    view==="flow"?"七段进度由台账推导":
    view==="proof"?"attempt 与产物哈希":"PRD 冻结版与确认口";
  const doc = el("doc");
  if(view==="proof"||view==="prd"){
    el("wrap").style.backgroundImage="none";
    el("lines").innerHTML=""; el("world").innerHTML="";
    doc.classList.remove("hidden"); doc.innerHTML = view==="proof"?viewProof():viewPrd();
  }else{
    el("wrap").style.backgroundImage="";
    doc.classList.add("hidden");
    const g = view==="system"?viewSystem():view==="unit"?viewUnit():viewFlow();
    el("world").innerHTML = (g.html||"")+`<svg class="lines" width="${g.w}" height="${g.h}">${g.paths||""}</svg>`;
    el("world").style.position="relative"; el("world").style.minHeight=g.h+"px";
  }
  const todo=DATA.todo.length;
  const nNeed=DATA.todo.filter(x=>x.kind==="需求确认").length;
  const nSign=DATA.todo.filter(x=>x.kind==="验收签收").length;
  const nHang=DATA.todo.filter(x=>x.kind==="停滞待查").length;
  const chip=(n,t,id)=>`<a href="#" id="${id}" class="${n?"":"dim"}" style="color:inherit;text-decoration:none;border-bottom:1px dotted #4b5563">${t} ${n}</a>`;
  el("foot").innerHTML = `<b>待你确认 ${todo} 项</b><span>${chip(nNeed,"需求确认","cNeed")} · ${chip(nSign,"验收签收","cSign")} · ${chip(nHang,"停滞待查","cHang")}</span><span style="margin-left:auto" class="pill">${esc(DATA.generated)} 生成 · 写入口：新建/拆单/确认/派单/开跑/复审/验收/签收/重派/取消 · ↻ 刷新</span>`;
  const nb = el("foot").querySelector("b");
  if (nb && todo) { nb.style.cursor = "pointer"; nb.title = "点这里去证据页签收"; nb.onclick = ()=>goView("proof"); }
  const bind=(id,fn)=>{const a=el(id); if(a) a.onclick=e=>{e.preventDefault();fn();};};
  bind("cSign", ()=>goView("proof"));
  bind("cNeed", ()=>{ const p=DATA.projects.find(x=>x.prd_ver && !x.prd_confirm); if(p){cur=p.id; sel=null; goView("proj");} });
  bind("cHang", ()=>stallBox());
}
el("plist").onclick = e=>{
  const h = e.target.closest(".khead");
  if(h){ const k=h.dataset.kk; railFold[k]=!railFold[k]; draw(); return; }
  const b=e.target.closest("button[data-p]");if(!b)return;cur=b.dataset.p;sel=(DATA.projects.find(x=>x.id===cur)?.tasks?.[0]?.task_id ?? null);draw();};
el("nlist").onclick = e=>{
  const d=e.target.closest("button[data-draft]");
  if(d){ draftEdit(d.dataset.draft); return; }
  const b=e.target.closest("button[data-n]");if(!b)return;sel=b.dataset.n;draw();};
document.querySelector(".bar").onclick = e=>{
  const b=e.target.closest("button[data-v]"); if(!b) return;
  view=b.dataset.v;
  document.querySelectorAll(".tab").forEach(t=>t.setAttribute("aria-pressed",String(t===b)));
  draw();
};
function goView(v){ view=v; document.querySelectorAll(".tab").forEach(t=>t.setAttribute("aria-pressed",String(t.dataset.v===v))); draw(); }
el("doc").addEventListener("click", e=>{
  const b=e.target.closest("button[data-scope]");
  if(b){ proofScope=b.dataset.scope; draw(); return; }
  if(e.target.id==="pkGo"){ signBatch(); return; }
  const all=e.target.closest("#pkAll");
  if(all){
    document.querySelectorAll("#doc input.pk").forEach(x=>{
      const t=x.dataset.t;
      if(all.checked) signPick.add(t); else signPick.delete(t);
      x.checked=all.checked;
    });
    const go=document.getElementById("pkGo");
    if(go) go.textContent="签收所选（"+signPick.size+"）";
  }
});
el("doc").addEventListener("change", e=>{
  const x=e.target.closest("input.pk"); if(!x) return;
  if(x.checked) signPick.add(x.dataset.t); else signPick.delete(x.dataset.t);
  const go=document.getElementById("pkGo");
  if(go) go.textContent="签收所选（"+signPick.size+"）";
});
el("world").onclick = e=>{
  const b=e.target.closest("button[data-sel]"); if(!b) return;
  const id=b.dataset.sel;
  if(id==="__prd"){view="prd";document.querySelectorAll(".tab").forEach(t=>t.setAttribute("aria-pressed",String(t.dataset.v==="prd")));draw();return;}
  if(id.startsWith("__s")){view="flow";draw();return;}
  if(id==="__verify"||id==="__sign"){view="proof";document.querySelectorAll(".tab").forEach(t=>t.setAttribute("aria-pressed",String(t.dataset.v==="proof")));draw();return;}
  sel=id; draw();
};
// —— 分栏宽度：可拖、记在本机、双击复位 ——
const W = {1:212, 2:296};
try { Object.assign(W, JSON.parse(localStorage.getItem("guli_wb_w") || "{}")); } catch(e) {}
const WMIN = {1:150, 2:200}, WMAX = {1:460, 2:680};
function applyW(){
  el("main").style.gridTemplateColumns = W[1]+"px 6px "+W[2]+"px 6px minmax(0,1fr)";
}
applyW();
let dragK = 0, dragX = 0, dragW = 0;
document.querySelectorAll(".split").forEach(sp=>{
  sp.addEventListener("pointerdown", e=>{
    dragK = +sp.dataset.k; dragX = e.clientX; dragW = W[dragK];
    sp.classList.add("drag");
    try { sp.setPointerCapture(e.pointerId); } catch(err) {}
    e.preventDefault();
  });
  sp.addEventListener("pointermove", e=>{
    if(!dragK) return;
    const next = dragW + (e.clientX - dragX);
    W[dragK] = Math.max(WMIN[dragK], Math.min(WMAX[dragK], Math.round(next)));
    applyW();
  });
  const stop = ()=>{
    if(!dragK) return;
    dragK = 0; sp.classList.remove("drag");
    try { localStorage.setItem("guli_wb_w", JSON.stringify({1:W[1], 2:W[2]})); } catch(err) {}
    draw();
  };
  sp.addEventListener("pointerup", stop);
  sp.addEventListener("pointercancel", stop);
  sp.addEventListener("dblclick", ()=>{ W[1]=212; W[2]=296; applyW(); draw(); });
});

document.querySelectorAll(".tab").forEach(t=>t.setAttribute("aria-pressed",String(t.dataset.v===view)));
draw();
</script></body></html>
"""


# ------------------------------------------------------- 写入（只开三个口）
TOKEN_FILE = os.path.join(ROOT, ".workbench-token")


def _token() -> str:
    """本机口令：首次启动生成，存仓库根的隐藏文件。

    它挡的是误触、别的网页跨站 POST、以及别的进程乱点——不是安全边界。
    真要防人，得先有账号体系；现在只有一台本机、一个 Owner。
    """
    if os.path.isfile(TOKEN_FILE):
        try:
            with open(TOKEN_FILE, encoding="utf-8") as fh:
                t = fh.read().strip()
            if t:
                return t
        except OSError:
            pass
    t = secrets.token_urlsafe(24)
    with open(TOKEN_FILE, "w", encoding="utf-8") as fh:
        fh.write(t)
    return t


def run_taskctl(argv, timeout=180):
    """面板的写操作一律转调 taskctl：状态机、门禁、账本只有一套，不在面板里复制。"""
    cmd = [sys.executable, os.path.join(ROOT, "scripts", "taskctl.py")]
    if os.path.abspath(DB) != os.path.join(ROOT, "factory.db"):
        cmd += ["--db", DB]  # 测试实例换了库，写操作也必须跟着换，别写进真账本
    cmd += list(argv)
    env = dict(os.environ)
    env.setdefault("GULI_ACTOR", "qingchun@面板")  # 账本里记清是谁在面板上点的
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                           timeout=timeout, encoding="utf-8", errors="replace", env=env)
    except subprocess.TimeoutExpired:
        return {"ok": False, "code": -1, "out": f"超时（{timeout}s），去命令行看结果"}
    except OSError as exc:
        return {"ok": False, "code": -1, "out": f"起不了 taskctl：{exc}"}
    out = (p.stdout or "").strip()
    if p.stderr and p.stderr.strip():
        out += ("\n" if out else "") + p.stderr.strip()
    return {"ok": p.returncode == 0, "code": p.returncode, "out": out or "(无输出)"}


OWNER = "qingchun"


def do_project(body):
    """新建项目 = 收 PRD + 冻结 v1；确认这一步不在同一按钮里做。"""
    pid = (body.get("project") or "").strip().upper()
    text = body.get("text") or ""
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9\-]{2,30}", pid):
        return 400, {"ok": False, "out": "项目编号只许大写字母、数字、连字符，3–31 位，例如 GULI-TAX"}
    if len(text) < 200:
        return 400, {"ok": False, "out": "PRD 正文太短（不到 200 字）。八个小节先写出来，标准不能省。"}
    tmp = os.path.join(ROOT, ".workbench-prd.md")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    try:
        r1 = run_taskctl(["prd", "--project", pid, "--file", tmp])
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    if not r1["ok"]:
        return 200, {"ok": False, "out": r1["out"] + "\n\n（PRD 未通过结构校验，没冻结、没建项目）"}
    r2 = run_taskctl(["prd-freeze", "--project", pid, "--by", OWNER])
    return 200, {"ok": r2["ok"], "out": r1["out"] + "\n\n" + r2["out"] +
                 ("\n\n下一步：点「确认需求」，确认后才会允许建单。" if r2["ok"] else "")}


def do_confirm(body):
    pid = (body.get("project") or "").strip().upper()
    if not pid:
        return 400, {"ok": False, "out": "缺项目编号"}
    r = run_taskctl(["prd-confirm", "--project", pid, "--by", OWNER, "--note", "工作台确认"])
    return 200, r


def _pending_request(task_id):
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5)
        row = con.execute("select id from approval_requests where task_id=? and status='pending' "
                          "order by requested_at desc limit 1", (task_id,)).fetchone()
        con.close()
        return row[0] if row else None
    except sqlite3.Error:
        return None


def do_approve(body):
    tid = (body.get("task") or "").strip()
    if not tid:
        return 400, {"ok": False, "out": "缺单号"}
    # 有待审批单时必须带单号答，不能绕过——否则「点一下通过」就成了后门
    req = _pending_request(tid)
    argv = ["approve", "--task", tid, "--by", OWNER, "--note", "工作台签收"]
    if req:
        argv += ["--request", req]
    return 200, run_taskctl(argv)


EXECUTORS = ("codex", "minimax", "deepseek", "deepseek-api", "minimax-api",
             "workbuddy", "doubao", "dsh-agent", "mock")
TASK_TYPES = ("research", "prd", "design", "code", "test", "content", "deploy", "review")


def _task_row(tid):
    """只读取一条工单（写入口做前置判断用，不缓存）。"""
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5)
        con.row_factory = sqlite3.Row
        row = con.execute("select task_id,project_id,execution_status,review_required,"
                          "review_verdict,weight from tasks where task_id=?", (tid,)).fetchone()
        con.close()
    except sqlite3.Error:
        return None
    return dict(row) if row else None


def _draft_argv(body):
    """把表单收成一条 taskctl draft 命令；返回 (argv, 错误说明)。"""
    pid = (body.get("project") or "").strip().upper()
    tid = (body.get("task_id") or "").strip().upper()
    title = (body.get("title") or "").strip()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9\-]{2,30}", pid):
        return None, "项目编号不合规"
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9\-]{2,30}", tid):
        return None, "单号只许大写字母、数字、连字符，形如 GULI-TAX-001"
    if len(title) < 4:
        return None, "标题太短：一句话写清这单要交什么"
    ttype = body.get("type") if body.get("type") in TASK_TYPES else "content"
    ex = body.get("executor") if body.get("executor") in EXECUTORS else "dsh-agent"
    raw = body.get("criteria") or []
    if isinstance(raw, str):
        raw = raw.splitlines()
    crit = [c.strip() for c in raw if isinstance(c, str) and c.strip()]
    argv = ["draft", "--project", pid, "--task-id", tid, "--add",
            "--title", title, "--type", ttype, "--executor", ex]
    unit = (body.get("unit") or "").strip()
    if unit:
        argv += ["--unit", unit]
    agent = (body.get("agent") or "").strip()
    if agent:
        argv += ["--agent", agent]
    inputs = [p.strip() for p in (body.get("inputs") or []) if isinstance(p, str) and p.strip()]
    if inputs:
        argv += ["--inputs", *inputs]
    if body.get("review"):
        argv.append("--review")
    raw_checks = body.get("checks") or []
    if isinstance(raw_checks, str):
        raw_checks = raw_checks.splitlines()
    checks = []
    for c in raw_checks:
        if not isinstance(c, str) or not c.strip():
            continue
        try:
            checks.append(json.dumps(json.loads(c), ensure_ascii=False))
        except json.JSONDecodeError as exc:
            return None, f"机器校验不是合法 JSON：{c.strip()[:40]}（{exc.msg}）"
    if checks:
        for c in checks:
            argv += ["--check", c]
    if crit:
        argv += ["--criteria", *crit]
    return {"argv": argv, "pid": pid, "tid": tid, "crit": crit, "checks": checks}, ""


def do_draft(body):
    """存拆单草稿：验收标准可以空；空的就只能停在草稿，派不出去、跑不起来。"""
    got, err = _draft_argv(body)
    if err:
        return 400, {"ok": False, "out": err}
    r = run_taskctl(got["argv"])
    if r["ok"] and not got["crit"]:
        r["out"] += "\n\n验收标准还空着：这单只是草稿，不会出现在台账工单里，也派不出去。"
    return 200, r


def do_task(body):
    """草稿转正：先存草稿，再 promote。标准没写齐时 promote 会被 taskctl 驳回。"""
    got, err = _draft_argv(body)
    if err:
        return 400, {"ok": False, "out": err}
    if not got["crit"]:
        r = run_taskctl(got["argv"])
        return 200, {"ok": False, "out": (r["out"] + "\n\n" if r["ok"] else "")
                     + "验收标准还是空的，不能建正式工单。先把它写成「看得见就能判」的句子："
                       "文件在哪、有几项、多少字、什么不许出现。"}
    r1 = run_taskctl(got["argv"])
    if not r1["ok"]:
        return 200, r1
    r2 = run_taskctl(["draft", "--project", got["pid"], "--task-id", got["tid"], "--promote"])
    return 200, {"ok": r2["ok"], "out": r1["out"] + "\n\n" + r2["out"] +
                 ("\n\n下一步：选执行器（已在单上）、派活走 taskctl assign / run。"
                  if r2["ok"] else "")}


def do_drop(body):
    """删草稿。只删 task_drafts 里的行，不碰任何正式工单。"""
    pid = (body.get("project") or "").strip().upper()
    tid = (body.get("task_id") or "").strip().upper()
    if not pid or not tid:
        return 400, {"ok": False, "out": "缺项目编号或单号"}
    return 200, run_taskctl(["draft", "--project", pid, "--task-id", tid, "--rm"])


def do_assign(body):
    """派单：只做 assign，不连开跑。状态机在 taskctl 那边判，面板不预判。"""
    tid = (body.get("task") or "").strip().upper()
    agent = (body.get("agent") or "").strip()
    ex = (body.get("executor") or "").strip()
    if not tid:
        return 400, {"ok": False, "out": "缺单号"}
    if not agent:
        return 400, {"ok": False, "out": "没选岗位"}
    if ex not in EXECUTORS:
        return 400, {"ok": False, "out": f"执行器只能是 {', '.join(EXECUTORS)}"}
    return 200, run_taskctl(["assign", "--task", tid, "--agent", agent,
                             "--executor", ex, "--note", "工作台派单"])


def do_run(body):
    """开跑：同步等执行器跑完（慢的通道可能几十秒），超时也只报结果不给假 PASS。"""
    tid = (body.get("task") or "").strip().upper()
    if not tid:
        return 400, {"ok": False, "out": "缺单号"}
    return 200, run_taskctl(["run", "--task", tid, "--note", "工作台开跑"], timeout=600)


def do_complete(body):
    """结单：把执行结果收口成 COMPLETED（登记交付物指纹）。轻活单这一步直接 VERIFIED。"""
    tid = (body.get("task") or "").strip().upper()
    if not tid:
        return 400, {"ok": False, "out": "缺单号"}
    return 200, run_taskctl(["complete", "--task", tid], timeout=300)


def do_verify(body):
    """验收：机器核验（证据齐不齐、哈希对不对、机器检查项过没过），通过才进 VERIFIED。"""
    tid = (body.get("task") or "").strip().upper()
    if not tid:
        return 400, {"ok": False, "out": "缺单号"}
    return 200, run_taskctl(["verify", "--task", tid], timeout=300)


def do_review(body):
    """复审：本机直连另一家族模型判 PASS/REJECT，结果落 review.json。

    只对「需独立复审且还没 PASS」的 COMPLETED 单开放，避免重跑已通过的复审白花钱。
    """
    tid = (body.get("task") or "").strip().upper()
    if not tid:
        return 400, {"ok": False, "out": "缺单号"}
    hit = _task_row(tid)
    if hit is None:
        return 404, {"ok": False, "out": f"台账里没有 {tid}"}
    if hit["execution_status"] != "COMPLETED":
        return 400, {"ok": False, "out": f"只有待验收(COMPLETED)的单能复审，当前 {hit['execution_status']}"}
    if not hit.get("review_required"):
        return 400, {"ok": False, "out": "这单不要求独立复审，直接点验收即可"}
    if hit.get("review_verdict") == "PASS":
        return 400, {"ok": False, "out": "这单复审已 PASS，直接点验收即可"}
    return 200, run_taskctl(["review", "--task", tid, "--local",
                             "--reviewer", "工作台复审"], timeout=900)


def do_retry(body):
    """重派：给 FAILED/BLOCKED（或复审 REJECT / 核验失败过）的单开新 attempt。"""
    tid = (body.get("task") or "").strip().upper()
    if not tid:
        return 400, {"ok": False, "out": "缺单号"}
    return 200, run_taskctl(["retry", "--task", tid], timeout=180)


def do_cancel(body):
    """取消：非终态的单标 CANCELLED，记原因，不删任何证据。"""
    tid = (body.get("task") or "").strip().upper()
    if not tid:
        return 400, {"ok": False, "out": "缺单号"}
    return 200, run_taskctl(["cancel", "--task", tid, "--note", "工作台取消"], timeout=120)


def do_fail(body):
    """挂起失败：分 content（活干错了）/ provider（通道坏了），后续走 retry。"""
    tid = (body.get("task") or "").strip().upper()
    if not tid:
        return 400, {"ok": False, "out": "缺单号"}
    kind = body.get("kind")
    if kind not in ("content", "provider"):
        return 400, {"ok": False, "out": "kind 只能是 content 或 provider"}
    note = (body.get("note") or "").strip()[:200]
    argv = ["fail", "--task", tid, "--kind", kind]
    if note:
        argv += ["--note", note]
    return 200, run_taskctl(argv, timeout=120)


def do_reqappr(body):
    """开一张 Owner 审批单：有单号、有有效期，过期作废，不会永久悬挂。"""
    tid = (body.get("task") or "").strip().upper()
    if not tid:
        return 400, {"ok": False, "out": "缺单号"}
    ttl = body.get("ttl_hours") or 48
    try:
        ttl = float(ttl)
    except (TypeError, ValueError):
        return 400, {"ok": False, "out": "有效期要填小时数"}
    if not 1 <= ttl <= 720:
        return 400, {"ok": False, "out": "有效期 1–720 小时"}
    note = (body.get("note") or "").strip()[:200] or "面板发起"
    return 200, run_taskctl(["request-approval", "--task", tid,
                             "--ttl-hours", str(ttl), "--note", note], timeout=120)


def do_unit(body):
    """功能单元：加 / 删 / 把工单挂上去。"""
    pid = (body.get("project") or "").strip().upper()
    if not pid:
        return 400, {"ok": False, "out": "缺项目编号"}
    if body.get("rm"):
        return 200, run_taskctl(["unit", "--project", pid, "--rm",
                                 str(body["rm"]).strip()], timeout=120)
    if body.get("bind"):
        tasks = [t.strip().upper() for t in (body.get("tasks") or []) if isinstance(t, str) and t.strip()]
        if not tasks:
            return 400, {"ok": False, "out": "挂单要给单号"}
        return 200, run_taskctl(["unit", "--project", pid, "--bind",
                                 str(body["bind"]).strip(), "--task", *tasks], timeout=120)
    uid = (body.get("add") or "").strip()
    name = (body.get("name") or "").strip()
    if not uid or not name:
        return 400, {"ok": False, "out": "加单元要给编号和名称"}
    argv = ["unit", "--project", pid, "--add", uid, "--name", name]
    if body.get("parent"):
        argv += ["--parent", str(body["parent"]).strip()]
    if body.get("kind") in ("stage", "module", "page", "misc"):
        argv += ["--kind", body["kind"]]
    return 200, run_taskctl(argv, timeout=120)


def do_seal(body):
    """定版：按字节从审稿件拷到成品，禁止人肉重抄；免二次复审必须留 diff 凭证。"""
    tid = (body.get("task") or "").strip().upper()
    src = (body.get("src") or "").strip()
    dst = (body.get("dst") or "").strip()
    if not tid or not src or not dst:
        return 400, {"ok": False, "out": "任务、审稿件、成品三个都要填"}
    argv = ["seal", "--task", tid, "--src", src, "--dst", dst]
    if body.get("attempt"):
        argv += ["--attempt", str(body["attempt"]).strip()]
    if body.get("waive"):
        prev = (body.get("prev") or "").strip()
        reason = (body.get("reason") or "").strip()
        if not prev or not reason:
            return 400, {"ok": False, "out": "免二次复审必须给上一稿和理由（没有 diff 凭证不许免）"}
        argv += ["--waive-rereview", "--prev", prev, "--waive-reason", reason]
    if body.get("register"):
        argv.append("--register")
    return 200, run_taskctl(argv, timeout=180)


def do_attach(body):
    """补档：把外部成品并入新 attempt（retry 后用），再走复审。"""
    tid = (body.get("task") or "").strip().upper()
    files = [f.strip() for f in (body.get("files") or []) if isinstance(f, str) and f.strip()]
    if not tid or not files:
        return 400, {"ok": False, "out": "任务和至少一个成品文件要填"}
    argv = ["attach", "--task", tid, "--files", *files]
    if body.get("attempt"):
        argv += ["--attempt", str(body["attempt"]).strip()]
    if body.get("note"):
        argv += ["--note", str(body["note"]).strip()[:200]]
    if body.get("append"):
        argv.append("--append")
    return 200, run_taskctl(argv, timeout=180)


def do_adopt(body):
    """补单：把协议之前就干完的外部任务登记进台账（只记事实，不动它的原始证据）。"""
    tid = (body.get("task_id") or "").strip().upper()
    pid = (body.get("project") or "").strip().upper()
    title = (body.get("title") or "").strip()
    agent = (body.get("agent") or "").strip() or "外部"
    attempt = (body.get("attempt") or "").strip()
    evidence = (body.get("evidence") or "").strip()
    missing = [n for n, v in (("单号", tid), ("项目", pid), ("标题", title),
                              ("原尝试编号", attempt), ("证据目录", evidence)) if not v]
    if missing:
        return 400, {"ok": False, "out": "还缺：" + "、".join(missing)}
    argv = ["adopt", "--task-id", tid, "--project", pid,
            "--type", body.get("type") or "content", "--title", title,
            "--agent", agent, "--executor", body.get("executor") or "dsh-agent",
            "--attempt", attempt, "--evidence", evidence]
    if body.get("status"):
        argv += ["--status", body["status"]]
    outs = [o.strip() for o in (body.get("outputs") or []) if isinstance(o, str) and o.strip()]
    if outs:
        argv += ["--outputs", *outs]
    crit = [c.strip() for c in (body.get("criteria") or []) if isinstance(c, str) and c.strip()]
    if crit:
        argv += ["--criteria", json.dumps(crit, ensure_ascii=False)]
    if body.get("review"):
        argv.append("--review")
    if body.get("note"):
        argv += ["--note", str(body["note"]).strip()[:200]]
    return 200, run_taskctl(argv, timeout=300)


def do_squad(body):
    """一句话召集：按 plan.json 建单 → 派人 → 分轮并行跑 → 汇总。慢，超时放宽。"""
    plan = (body.get("plan") or "").strip()
    if not plan:
        return 400, {"ok": False, "out": "缺 plan.json 路径"}
    if not os.path.isfile(plan):
        return 400, {"ok": False, "out": f"plan 文件不存在：{plan}"}
    argv = ["squad", "--plan", plan]
    if body.get("project"):
        argv += ["--project", str(body["project"]).strip().upper()]
    if body.get("verify"):
        argv.append("--verify")
    return 200, run_taskctl(argv, timeout=1800)


def do_goal(body):
    """阶段目标：create/list/start/report/done/rework/sync。reported 不等于 done。"""
    action = (body.get("action") or "list").strip()
    if action not in ("create", "list", "start", "report", "done", "rework", "sync"):
        return 400, {"ok": False, "out": f"不认的动作：{action}"}
    argv = ["goal", action]
    for key, flag in (("project", "--project"), ("goal", "--goal"), ("name", "--name"),
                      ("acceptance", "--acceptance"), ("evidence", "--evidence"),
                      ("note", "--note"), ("plan", "--plan")):
        val = (body.get(key) or "").strip() if isinstance(body.get(key), str) else ""
        if val:
            argv += [flag, val]
    tasks = [t.strip().upper() for t in (body.get("tasks") or []) if isinstance(t, str) and t.strip()]
    if tasks:
        argv += ["--tasks", *tasks]
    if action == "create" and not (body.get("project") and body.get("name") and body.get("acceptance")):
        return 400, {"ok": False, "out": "建目标要给项目、阶段名、一句验收标准"}
    return 200, run_taskctl(argv, timeout=180)


def do_baseline(body):
    """开工前快照：把仓库现状（清单 + 哈希）存档，证明这轮只动了该动的文件。"""
    tid = (body.get("task") or "").strip().upper()
    if not tid:
        return 400, {"ok": False, "out": "缺单号"}
    argv = ["baseline", "--task", tid]
    if body.get("attempt"):
        argv += ["--attempt", str(body["attempt"]).strip()]
    dirs = [d.strip() for d in (body.get("dirs") or []) if isinstance(d, str) and d.strip()]
    if dirs:
        if any(not os.path.isdir(os.path.join(ROOT, d)) and not os.path.isdir(d) for d in dirs):
            return 400, {"ok": False, "out": "范围目录不存在"}
        argv += ["--dirs", *dirs]
    if body.get("force"):
        argv.append("--force")
    return 200, run_taskctl(argv, timeout=300)


def do_bdiff(body):
    """快照比对：列出跑完之后新增 / 改动 / 删掉的文件，只读。"""
    tid = (body.get("task") or "").strip().upper()
    if not tid:
        return 400, {"ok": False, "out": "缺单号"}
    argv = ["baseline-diff", "--task", tid]
    if body.get("attempt"):
        argv += ["--attempt", str(body["attempt"]).strip()]
    if body.get("note"):
        argv += ["--note", str(body["note"]).strip()[:200]]
    return 200, run_taskctl(argv, timeout=180)


def do_deliver(body):
    """重定交付清单：把过程件剔出去，只留契约交付物（必须在已登记产物里挑）。"""
    tid = (body.get("task") or "").strip().upper()
    files = [f.strip() for f in (body.get("files") or []) if isinstance(f, str) and f.strip()]
    reason = (body.get("reason") or "").strip()
    if not tid or not files:
        return 400, {"ok": False, "out": "单号和至少一个交付物要填"}
    if not reason:
        return 400, {"ok": False, "out": "要写一句理由：为什么只留这些（会进账本）"}
    argv = ["deliverables", "--task", tid, "--files", *files, "--reason", reason[:200]]
    if body.get("attempt"):
        argv += ["--attempt", str(body["attempt"]).strip()]
    return 200, run_taskctl(argv, timeout=180)


def do_search(body):
    """只读检索证据与文档（FTS5 trigram，中文不分词）。"""
    q = (body.get("query") or "").strip()
    if len(q) < 2:
        return 400, {"ok": False, "out": "关键词至少 2 个字"}
    limit = body.get("limit") or 8
    try:
        limit = max(1, min(30, int(limit)))
    except (TypeError, ValueError):
        limit = 8
    return 200, run_taskctl(["search", "--query", q, "--limit", str(limit)], timeout=180)


def do_doctor(body):
    """环境体检：路径、库、证据根、执行器配置；只读。"""
    return 200, run_taskctl(["doctor"], timeout=180)


_RENDER_CACHE = {"key": None, "html": None}


def render_html():
    """渲染整页。台账文件没变就复用上一份——单人用不着每 1 秒重查 600 条事件。

    失效靠 mtime+size：命令行 taskctl 写完库，文件变了，下一页自然重渲染。
    """
    try:
        st = os.stat(DB)
        key = (DB, st.st_mtime_ns, st.st_size)
    except OSError:
        key = None
    if key is not None and _RENDER_CACHE["key"] == key and _RENDER_CACHE["html"]:
        return _RENDER_CACHE["html"]
    data = load()
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    html = HTML.replace("__DATA__", payload).replace("__TOKEN__", _token())
    if key is not None:
        _RENDER_CACHE["key"] = key
        _RENDER_CACHE["html"] = html
    return html


def text_summary():
    data = load()
    print(f"谷粒软件工厂 · 工单工作台（只读） {data['generated']}")
    print(f"项目 {len(data['projects'])} 个｜待你确认 {len(data['todo'])} 项")
    for p in data["projects"]:
        c = p["counts"]
        print(f"  {p['name']:<10} {p['total']:>3} 单  "
              f"验 {(c.get('VERIFIED', 0)):>2}  签 {(c.get('OWNER_APPROVED', 0)):>2}  "
              f"跑 {(c.get('RUNNING', 0)):>2}  败 {(c.get('FAILED', 0)):>2}  "
              f"PRD {'有' if p['prd'] else '无'}")


class Handler(BaseHTTPRequestHandler):
    server_version = "GuliWorkbench"

    def log_message(self, *a):
        pass

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/data":
            body = json.dumps(load(), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if path not in ("/", "/index.html"):
            self.send_response(404)
            self.end_headers()
            return
        body = render_html().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _say(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        path = self.path.split("?")[0]
        routes = {"/api/project": do_project, "/api/confirm": do_confirm, "/api/approve": do_approve,
                  "/api/draft": do_draft, "/api/task": do_task, "/api/drop": do_drop,
                  "/api/assign": do_assign, "/api/run": do_run, "/api/verify": do_verify,
                  "/api/complete": do_complete, "/api/review": do_review,
                  "/api/retry": do_retry, "/api/cancel": do_cancel,
                  "/api/fail": do_fail, "/api/reqappr": do_reqappr,
                  "/api/unit": do_unit, "/api/seal": do_seal, "/api/attach": do_attach,
                  "/api/adopt": do_adopt, "/api/squad": do_squad, "/api/goal": do_goal,
                  "/api/baseline": do_baseline, "/api/bdiff": do_bdiff,
                  "/api/deliver": do_deliver, "/api/search": do_search,
                  "/api/doctor": do_doctor}
        fn = routes.get(path)
        if not fn:
            return self._say(404, {"ok": False, "out": f"没有这个写入口：{path}"})
        if self.headers.get("X-Guli-Token") != _token():
            return self._say(403, {"ok": False, "out": "口令不对：写入口只接受本机页面发起的请求"})
        origin = self.headers.get("Origin") or ""
        if origin and "127.0.0.1" not in origin and "localhost" not in origin:
            return self._say(403, {"ok": False, "out": f"拒绝跨站请求（Origin={origin}）"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if n <= 0 or n > 400_000:
            return self._say(400, {"ok": False, "out": "请求体大小不对"})
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self._say(400, {"ok": False, "out": "请求体不是合法 JSON"})
        code, obj = fn(body if isinstance(body, dict) else {})
        if code == 200 and isinstance(obj, dict) and obj.get("ok"):
            _RENDER_CACHE["key"] = None  # 写完立刻让下一页重渲染，不等 mtime 判定
        return self._say(code, obj)


def main():
    global DB
    ap = argparse.ArgumentParser()
    ap.add_argument("--serve", type=int, default=0)
    ap.add_argument("--out", default="")
    ap.add_argument("--db", default="", help="换个台账（测试用，默认 factory.db）")
    args = ap.parse_args()
    if args.db:
        DB = os.path.abspath(args.db)
    if not os.path.isfile(DB):
        print(f"[ERR] 找不到台账 {DB}")
        return 2
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(render_html())
        print(f"[OK] {args.out}")
        return 0
    if args.serve:
        srv = ThreadingHTTPServer(("127.0.0.1", args.serve), Handler)
        print(f"谷粒工单工作台：http://127.0.0.1:{args.serve}/  （只读，Ctrl+C 停）", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0
    text_summary()
    return 0


if __name__ == "__main__":
    sys.exit(main())




