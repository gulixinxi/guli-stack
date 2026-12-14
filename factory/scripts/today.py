# -*- coding: utf-8 -*-
"""谷粒软件工厂 · 今日待你确认（只用标准库，只读台账）

用法：
    python scripts\today.py                 # 打印文本版
    python scripts\today.py --out docs\reports\today.html
    python scripts\today.py --serve 8801    # 浏览器看 http://127.0.0.1:8801

只读打开 factory.db；本页不写台账、不改状态。
"""
import argparse
import html
import os
import sqlite3
import sys
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "factory.db")

TERMINAL = ("VERIFIED", "OWNER_APPROVED", "CANCELLED")

CSS = """
body{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;margin:0;background:#f4f6f8;color:#1b2330}
header{background:#1f3a5f;color:#fff;padding:14px 22px;display:flex;gap:16px;align-items:baseline}
header b{font-size:17px}
header span{color:#b9cbe0;font-size:13px}
main{max-width:1060px;margin:22px auto;padding:0 16px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:16px}
.kpi{background:#fff;border-radius:10px;padding:14px;text-align:center;box-shadow:0 1px 3px rgba(0,0,0,.07)}
.kpi .n{font-size:26px;font-weight:700;color:#1f3a5f}
.kpi .l{font-size:12px;color:#667085;margin-top:4px}
.card{background:#fff;border-radius:10px;padding:16px 18px;box-shadow:0 1px 3px rgba(0,0,0,.07);margin-bottom:16px}
.card h3{margin:0 0 10px;font-size:15px;display:flex;align-items:center;gap:8px}
.card h3 .cnt{font-size:12px;font-weight:400;color:#667085}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:7px 8px;border-bottom:1px solid #eceff1;text-align:left;vertical-align:top}
th{background:#f2f5f7;font-weight:600}
.pill{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;background:#eceff1;color:#37474f}
.pill.bad{background:#fde7e5;color:#b3261e}
.pill.ok{background:#e3f4e8;color:#1a7f37}
.pill.wait{background:#fff4d6;color:#8a5a00}
.muted{color:#667085;font-size:12px}
"""


def ago(ts):
    try:
        dt = datetime.fromisoformat(str(ts))
    except (TypeError, ValueError):
        return "—"
    ref = datetime.now(dt.tzinfo) if dt.tzinfo else datetime.now()
    sec = (ref - dt).total_seconds()
    if sec < 0:
        return "刚刚"
    if sec < 3600:
        return f"{int(sec // 60)} 分钟前"
    if sec < 86400:
        return f"{sec / 3600:.1f} 小时前"
    return f"{sec / 86400:.1f} 天前"


def short(text, n=52):
    text = (text or "").replace("\n", " ").strip()
    return text if len(text) <= n else text[:n] + "…"


def pick_note(row):
    """最后一条太薄（如 exit_code=1）时，退到最近一条有内容的记录。"""
    last = (row.get("last_note") or "").strip()
    if len(last) >= 18 or row.get("execution_status") in ("VERIFIED", "OWNER_APPROVED"):
        return last
    return (row.get("last_detail") or "").strip() or last


def collect(db_path=DB):
    if not os.path.isfile(db_path):
        raise SystemExit(f"[ERR] 找不到台账 {db_path}")
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        stalled = [dict(r) for r in con.execute(
            "SELECT task_id, project_id, execution_status, executor, title, updated_at "
            "FROM tasks WHERE execution_status NOT IN (?,?,?) ORDER BY updated_at",
            TERMINAL)]
        cutoff = (datetime.now() - timedelta(days=7)).isoformat(timespec="seconds")
        recent = [dict(r) for r in con.execute(
            "SELECT t.task_id, t.execution_status, t.executor, t.title, MAX(e.ts) AS last_ts, "
            "  (SELECT note FROM events x WHERE x.task_id=t.task_id ORDER BY x.rowid DESC LIMIT 1) AS last_note, "
            "  (SELECT note FROM events x WHERE x.task_id=t.task_id AND length(coalesce(x.note,'')) >= 18 "
            "   ORDER BY x.rowid DESC LIMIT 1) AS last_detail "
            "FROM tasks t JOIN events e ON e.task_id=t.task_id "
            "GROUP BY t.task_id HAVING last_ts >= ? ORDER BY last_ts DESC LIMIT 12",
            (cutoff,))]
        pending = [dict(r) for r in con.execute(
            "SELECT task_id, requested_at, expires_at, note FROM approval_requests "
            "WHERE status='pending' ORDER BY requested_at")]
        week = (datetime.now() - timedelta(days=7)).isoformat(timespec="seconds")
        new_week = con.execute(
            "SELECT COUNT(*) c FROM tasks WHERE created_at >= ?", (week,)).fetchone()["c"]
        total = con.execute("SELECT COUNT(*) c FROM tasks").fetchone()["c"]
        return {"stalled": stalled, "recent": recent, "pending": pending,
                "new_week": new_week, "total": total}
    finally:
        con.close()


def render_html(d):
    today = datetime.now().strftime("%Y-%m-%d")

    s_rows = "".join(
        f"<tr><td>{html.escape(r['task_id'])}</td>"
        f"<td class='muted'>{html.escape(r['project_id'] or '')}</td>"
        f"<td><span class='pill {'bad' if r['execution_status'] == 'FAILED' else 'wait'}'>"
        f"{html.escape(r['execution_status'])}</span></td>"
        f"<td>{html.escape(r['executor'] or '—')}</td>"
        f"<td>{html.escape(short(r['title'], 30))}</td>"
        f"<td class='muted'>{ago(r['updated_at'])}</td></tr>"
        for r in d["stalled"]) or "<tr><td colspan=6 class='muted'>没有非终态的单</td></tr>"

    r_rows = "".join(
        f"<tr><td>{html.escape(r['task_id'])}</td>"
        f"<td><span class='pill {'ok' if r['execution_status'] in ('VERIFIED', 'OWNER_APPROVED') else 'bad'}'>"
        f"{html.escape(r['execution_status'])}</span></td>"
        f"<td class='muted'>{html.escape(short(pick_note(r), 60))}</td>"
        f"<td class='muted'>{ago(r['last_ts'])}</td></tr>"
        for r in d["recent"]) or "<tr><td colspan=4 class='muted'>近 7 天没有动作</td></tr>"

    p_rows = "".join(
        f"<tr><td>{html.escape(r['task_id'])}</td>"
        f"<td class='muted'>{html.escape(short(r['note'], 50))}</td>"
        f"<td class='muted'>{ago(r['requested_at'])}</td>"
        f"<td class='muted'>{html.escape(str(r['expires_at'] or '—'))}</td></tr>"
        for r in d["pending"]) or "<tr><td colspan=4 class='muted'>没有待答的审批单</td></tr>"

    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>工厂 · 今日待你确认</title><style>{CSS}</style></head><body>
<header><b>谷粒软件工厂</b><span>今日待你确认 · {today}</span></header>
<main>
<div class="kpis">
  <div class="kpi"><div class="n">{len(d['stalled'])}</div><div class="l">卡住或未收口</div></div>
  <div class="kpi"><div class="n">{len(d['recent'])}</div><div class="l">近 7 天有动作</div></div>
  <div class="kpi"><div class="n">{len(d['pending'])}</div><div class="l">待你审批</div></div>
  <div class="kpi"><div class="n">{d['new_week']}</div><div class="l">近 7 天新增（共 {d['total']} 单）</div></div>
</div>

<div class="card"><h3>一、卡住或未收口 <span class="cnt">已排除 VERIFIED / OWNER_APPROVED / CANCELLED</span></h3>
<table><tr><th>单号</th><th>项目</th><th>状态</th><th>执行器</th><th>标题</th><th>上次变动</th></tr>{s_rows}</table></div>

<div class="card"><h3>二、近 7 天有动作 <span class="cnt">附最后一条有内容的台账记录</span></h3>
<table><tr><th>单号</th><th>状态</th><th>最后一条记录</th><th>时间</th></tr>{r_rows}</table></div>

<div class="card"><h3>三、待你审批 <span class="cnt">过期即作废，不永久悬挂</span></h3>
<table><tr><th>单号</th><th>事由</th><th>提出</th><th>到期</th></tr>{p_rows}</table></div>

<p class="muted">只读本页：数据来自 {html.escape(DB)}，本页不写台账、不改状态。
收口命令：<code>taskctl board</code> / <code>taskctl idle</code> / <code>taskctl approvals</code>。</p>
</main></body></html>"""


def render_text(d):
    lines = [f"工厂今日 {datetime.now().strftime('%Y-%m-%d %H:%M')}",
             f"卡住或未收口 {len(d['stalled'])} 单｜近 7 天有动作 {len(d['recent'])} 单｜"
             f"待审批 {len(d['pending'])}｜近 7 天新增 {d['new_week']}（共 {d['total']} 单）", ""]
    if d["stalled"]:
        lines.append("— 卡住或未收口 —")
        for r in d["stalled"]:
            lines.append(f"  {r['task_id']:<18} {r['execution_status']:<12} {r['executor'] or '—':<12} "
                         f"{ago(r['updated_at'])}")
        lines.append("")
    if d["pending"]:
        lines.append("— 待你审批 —")
        for r in d["pending"]:
            lines.append(f"  {r['task_id']:<18} {short(r['note'], 40)}")
        lines.append("")
    if not d["stalled"] and not d["pending"]:
        lines.append("今天没有需要你动手的单。")
    return "\n".join(lines)


def serve(port, db_path):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            body = render_html(collect(db_path)).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    print(f"工厂今日页：http://127.0.0.1:{port}  （Ctrl+C 停止）")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


def main(argv=None):
    ap = argparse.ArgumentParser(description="工厂今日待你确认")
    ap.add_argument("--db", default=DB)
    ap.add_argument("--out", help="把 HTML 写到这个路径")
    ap.add_argument("--serve", type=int, help="在本机端口开页面")
    args = ap.parse_args(argv)

    d = collect(args.db)
    if args.out:
        out = os.path.abspath(args.out)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write(render_html(d))
        print(f"[OK] 已写出 {out}")
    if args.serve:
        serve(args.serve, args.db)
        return 0
    if not args.out:
        print(render_text(d))
    return 0


if __name__ == "__main__":
    sys.exit(main())