#!/usr/bin/env python3
"""账本与岗位槽位的单元测试（离线、不碰真实 evidence）。

运行：python -B -m unittest -v tests.test_ledger_slots
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import taskctl  # noqa: E402


class LedgerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self._old_ev = taskctl.EVIDENCE_ROOT
        taskctl.EVIDENCE_ROOT = Path(self.tmp.name) / "evidence"

    def tearDown(self) -> None:
        taskctl.EVIDENCE_ROOT = self._old_ev
        self.tmp.cleanup()

    def test_append_seq_increments_and_parses(self) -> None:
        taskctl.ledger_append("GULI-TEST-001", "A01", "created", "taskctl", {"a": 1})
        taskctl.ledger_append("GULI-TEST-001", "A01", "status", "orchestrator", {"to": "ASSIGNED"})
        recs = taskctl.ledger_read("GULI-TEST-001", "A01")
        self.assertEqual([r["seq"] for r in recs], [1, 2])
        self.assertEqual(recs[0]["event"], "created")
        self.assertEqual(taskctl.ledger_file_problems(taskctl.ledger_file("GULI-TEST-001", "A01")), [])

    def test_half_line_is_ignored_and_repaired(self) -> None:
        path = taskctl.ledger_file("GULI-TEST-002", "A01")
        taskctl.ledger_append("GULI-TEST-002", "A01", "created", "taskctl")
        # 模拟崩溃：最后一行只写了一半
        with path.open("a", encoding="utf-8") as fh:
            fh.write('{"seq": 2, "event": "sta')
        self.assertEqual(len(taskctl.ledger_read("GULI-TEST-002", "A01")), 1)
        taskctl.ledger_append("GULI-TEST-002", "A01", "status", "orchestrator")
        recs = taskctl.ledger_read("GULI-TEST-002", "A01")
        self.assertEqual([r["seq"] for r in recs], [1, 2])
        self.assertTrue(path.read_text(encoding="utf-8").endswith("\n"))

    def test_problems_catch_gap_and_empty(self) -> None:
        self.assertTrue(taskctl.ledger_file_problems(Path(self.tmp.name) / "nope.jsonl"))
        path = taskctl.ledger_file("GULI-TEST-003", "A01")
        taskctl.ledger_append("GULI-TEST-003", "A01", "created", "taskctl")
        taskctl.ledger_append("GULI-TEST-003", "A01", "status", "taskctl")
        lines = path.read_text(encoding="utf-8").splitlines()
        path.write_text("\n".join([lines[0], '{"seq": 3, "event": "status"}']) + "\n", encoding="utf-8")
        probs = taskctl.ledger_file_problems(path)
        self.assertTrue(any("seq 不连续" in p for p in probs), probs)

    def test_fingerprint_changes_when_file_changes(self) -> None:
        f = Path(self.tmp.name) / "out.md"
        f.write_text("v1", encoding="utf-8")
        prints = taskctl.deliverables_fingerprint([str(f)])
        self.assertEqual(prints[0]["bytes"], 2)
        f.write_text("v2 more", encoding="utf-8")
        self.assertNotEqual(taskctl.deliverables_fingerprint([str(f)])[0]["sha256"], prints[0]["sha256"])

    def test_seed_old_attempt_is_marked_imported(self) -> None:
        f = Path(self.tmp.name) / "out.md"
        f.write_text("v1", encoding="utf-8")
        at = {"status": "COMPLETED", "exit_code": 0, "output_files": [str(f)]}
        self.assertTrue(taskctl.ledger_seed_if_missing("GULI-TEST-004", "A01", at))
        rec = taskctl.ledger_read("GULI-TEST-004", "A01")[0]
        self.assertEqual(rec["event"], "imported")
        self.assertIn("不代表当时的真实顺序", rec["data"]["note"])
        self.assertFalse(taskctl.ledger_seed_if_missing("GULI-TEST-004", "A01", at))


class SlotTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self._old_bots = taskctl.BOTS_PATH
        taskctl.BOTS_PATH = Path(self.tmp.name) / "bots.json"
        taskctl.write_json(taskctl.BOTS_PATH, json.loads(json.dumps(taskctl.DEFAULT_BOTS)))

    def tearDown(self) -> None:
        taskctl.BOTS_PATH = self._old_bots
        self.tmp.cleanup()

    def _bind(self, *argv: str) -> int:
        return taskctl.cmd_slot(taskctl.build_parser().parse_args([*argv]))

    def test_slot_name_resolution(self) -> None:
        self.assertEqual(taskctl.resolve_agent("执行01")[0], "谷粒·执行01")
        self.assertIsNone(taskctl.resolve_agent("未知岗位")[1])
        self.assertEqual(taskctl.resolve_agent("谷粒·执行01-MMX")[0], "谷粒·执行01")

    def test_model_swap_keeps_slot_identity(self) -> None:
        self._bind("slot", "bind", "--slot", "执行01", "--name", "谷粒·执行01",
                   "--bot-id", "session-x", "--model", "MiniMax-M3.1-Flash")
        self._bind("slot", "bind", "--slot", "执行01", "--model", "deepseek-flash",
                   "--executor", "deepseek-api")
        slot = taskctl.find_slot("执行01")
        self.assertEqual(slot["bot_id"], "session-x")
        self.assertEqual(slot["name"], "谷粒·执行01")
        self.assertEqual(slot["model"], "deepseek-flash")

    def test_bind_instructions_and_brief(self) -> None:
        import contextlib, io
        self._bind("slot", "bind", "--slot", "口播01", "--name", "谷粒·口播01",
                   "--role", "video", "--instructions", "docs/agents/roles/口播手.md")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self._bind("slot", "brief", "--slot", "口播01")
        self.assertIn("{{PROJECT}}", out.getvalue())
        self.assertIn("谷粒·口播01", out.getvalue())

    def test_disable_keeps_bot_id(self) -> None:
        self._bind("slot", "disable", "--slot", "复审01")
        slot = taskctl.find_slot("复审01")
        self.assertFalse(slot["enabled"])
        self._bind("slot", "enable", "--slot", "复审01")
        self.assertTrue(taskctl.find_slot("复审01")["enabled"])


class HygieneTest(unittest.TestCase):
    def test_scrub_hides_secrets_and_paths(self) -> None:
        raw = ("Bearer abcdef123456 key=sk-abcdef123456 https://x/?token=zzz "
               f"{taskctl.ROOT / 'evidence'} session-44ba8e11-2d36-456b-9813-466b856ecf04")
        out = taskctl.scrub(raw)
        self.assertIn("Bearer [hidden]", out)
        self.assertNotIn("sk-abcdef123456", out)
        self.assertNotIn("token=zzz", out)
        self.assertIn("<path>", out)
        self.assertNotIn("466b856ecf04", out)

    def test_fmt_age(self) -> None:
        self.assertEqual(taskctl._fmt_age(None), "-")
        self.assertEqual(taskctl._fmt_age(30), "30m")
        self.assertEqual(taskctl._fmt_age(180), "3.0h")
        self.assertEqual(taskctl._fmt_age(60 * 24 * 2), "2.0d")

    def test_plan_stages_validation(self) -> None:
        tasks = [{"task_id": "GULI-X-001"}, {"task_id": "GULI-X-002"}]
        ok = {"tasks": tasks, "stages": [{"name": "初稿", "acceptance": "有正文",
                                          "tasks": ["GULI-X-001"]}]}
        self.assertEqual(len(taskctl.plan_stages(ok)), 1)
        with self.assertRaises(SystemExit):
            taskctl.plan_stages({"tasks": tasks, "stages": [{"name": "缺标准"}]})
        with self.assertRaises(SystemExit):
            taskctl.plan_stages({"tasks": tasks, "stages": [
                {"name": "引用不存在", "acceptance": "x", "tasks": ["GULI-X-999"]}]})


class P2Test(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self._old_search_db = taskctl.SEARCH_DB
        self._old_roots = taskctl._search_roots
        taskctl.SEARCH_DB = Path(self.tmp.name) / "search.db"
        self.docs = Path(self.tmp.name) / "docs"
        self.docs.mkdir()
        (self.docs / "a.md").write_text("昌乐县鸿源便利店，主推方山苹果。", encoding="utf-8")
        (self.docs / "b.txt").write_text("账本只追加不改写。", encoding="utf-8")
        taskctl._search_roots = lambda: [self.docs]

    def tearDown(self) -> None:
        taskctl.SEARCH_DB = self._old_search_db
        taskctl._search_roots = self._old_roots
        self.tmp.cleanup()

    def test_search_hits_chinese_and_skips_unchanged(self) -> None:
        con = taskctl.sqlite3.connect(taskctl.SEARCH_DB)
        try:
            stats = taskctl.search_index(con)
            self.assertEqual(stats["added"], 2)
            self.assertEqual(taskctl.search_index(con)["skipped"], 2)
            hits = taskctl.search_query(con, "鸿源便利店", 5)
            self.assertTrue(hits and hits[0][0].replace("\\", "/").endswith("a.md"), hits)
            # 两个字也要能命中（走 LIKE 兜底）
            self.assertTrue(taskctl.search_query(con, "账本", 5))
        finally:
            con.close()

    def test_approval_expiry_marks_stale(self) -> None:
        db = Path(self.tmp.name) / "t.db"
        con = taskctl.connect(db)
        taskctl.init_db(con)
        con.execute("INSERT INTO approval_requests(id,task_id,requested_at,expires_at,status,note) "
                    "VALUES('APR-T1','GULI-X-001','2026-01-01T00:00:00+08:00',"
                    "'2026-01-02T00:00:00+08:00','pending','t')")
        con.commit()
        req = taskctl.approval_pending(con, "GULI-X-001")
        self.assertEqual(req["status"], "expired")
        con.close()

    def test_approval_pending_returns_none_when_answered(self) -> None:
        db = Path(self.tmp.name) / "t2.db"
        con = taskctl.connect(db)
        taskctl.init_db(con)
        con.execute("INSERT INTO approval_requests(id,task_id,requested_at,expires_at,status) "
                    "VALUES('APR-T2','GULI-X-002','2026-01-01T00:00:00+08:00',"
                    "'2027-01-01T00:00:00+08:00','answered')")
        con.commit()
        self.assertIsNone(taskctl.approval_pending(con, "GULI-X-002"))
        con.close()


    def test_approvals_list_refreshes_expired(self) -> None:
        db = Path(self.tmp.name) / "t3.db"
        con = taskctl.connect(db)
        taskctl.init_db(con)
        con.execute("INSERT INTO approval_requests(id,task_id,requested_at,expires_at,status,note) "
                    "VALUES('APR-T3','GULI-X-003','2026-01-01T00:00:00+08:00',"
                    "'2026-01-02T00:00:00+08:00','pending','t')")
        con.commit()
        self.assertEqual(taskctl.expire_stale(con), 1)
        row = con.execute("SELECT status FROM approval_requests WHERE id='APR-T3'").fetchone()
        self.assertEqual(row[0], "expired")
        con.close()

    def test_direct_approve_writes_ledger(self) -> None:
        task_id, attempt = "GULI-X-004", "A01"
        base = Path(self.tmp.name) / "ev"
        old_root = taskctl.EVIDENCE_ROOT
        taskctl.EVIDENCE_ROOT = base
        try:
            taskctl.ledger_append(task_id, attempt, "created", "owner:qingchun", {"title": "t"})
            taskctl.ledger_append(task_id, attempt, "approval_answered", "owner:qingchun",
                                  {"approval_id": "direct", "decision": "approve"})
            events = taskctl.ledger_read(task_id, attempt)
            self.assertEqual([e["event"] for e in events], ["created", "approval_answered"])
            self.assertEqual(events[-1]["data"]["approval_id"], "direct")
        finally:
            taskctl.EVIDENCE_ROOT = old_root


class WeightTest(unittest.TestCase):
    """轻活单：complete 即 VERIFIED，不进复审/审批。"""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self._old_ev = taskctl.EVIDENCE_ROOT
        taskctl.EVIDENCE_ROOT = Path(self.tmp.name) / "evidence"
        self.db = Path(self.tmp.name) / "w.db"
        con = taskctl.connect(self.db)
        taskctl.init_db(con)
        for tid, weight in (("GULI-W-001", "light"), ("GULI-W-002", "standard")):
            con.execute(
                "INSERT INTO tasks(task_id,project_id,task_type,title,input_files,input_hashes,"
                "allowed_scope,forbidden_scope,acceptance_criteria,execution_status,attempt_id,"
                "created_at,updated_at,owner_agent,weight) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (tid, "TEST", "content", "t", "[]", "{}", "{}", "{}", '["x"]',
                 "RUNNING", "A01", "2026-01-01T00:00:00+08:00",
                 "2026-01-01T00:00:00+08:00", "qingchun", weight))
            con.execute("INSERT INTO attempts(attempt_id,task_id,executor,status,exit_code) "
                        "VALUES('A01',?,?,?,0)", (tid, "deepseek-api", "RUNNING"))
        con.commit()
        taskctl.ledger_append("GULI-W-001", "A01", "created", "taskctl", {"weight": "light"})
        taskctl.ledger_append("GULI-W-002", "A01", "created", "taskctl", {"weight": "standard"})
        con.close()

    def tearDown(self) -> None:
        taskctl.close_all()
        taskctl.EVIDENCE_ROOT = self._old_ev
        self.tmp.cleanup()

    def _complete(self, task_id: str) -> None:
        from argparse import Namespace
        taskctl.cmd_complete(Namespace(task_id=task_id, db=str(self.db), relay=False))

    def test_light_complete_goes_straight_to_verified(self) -> None:
        self.assertTrue(taskctl.is_light({"weight": "light"}))
        self.assertFalse(taskctl.is_light({"weight": "standard"}))
        self._complete("GULI-W-001")
        con = taskctl.connect(self.db)
        status = con.execute("SELECT execution_status FROM tasks WHERE task_id='GULI-W-001'").fetchone()[0]
        con.close()
        self.assertEqual(status, "VERIFIED")
        events = [e["event"] for e in taskctl.ledger_read("GULI-W-001", "A01")]
        self.assertEqual(events[-1], "status")

    def test_standard_complete_stops_at_completed(self) -> None:
        self._complete("GULI-W-002")
        con = taskctl.connect(self.db)
        status = con.execute("SELECT execution_status FROM tasks WHERE task_id='GULI-W-002'").fetchone()[0]
        con.close()
        self.assertEqual(status, "COMPLETED")


class P3Test(unittest.TestCase):
    """交接有账：等谁、等多久、失败类型、定版凭证。"""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self._old_ev = taskctl.EVIDENCE_ROOT
        taskctl.EVIDENCE_ROOT = Path(self.tmp.name) / "evidence"
        self.db = Path(self.tmp.name) / "p3.db"
        con = taskctl.connect(self.db)
        taskctl.init_db(con)
        con.execute(
            "INSERT INTO tasks(task_id,project_id,task_type,title,input_files,input_hashes,"
            "allowed_scope,forbidden_scope,acceptance_criteria,execution_status,attempt_id,"
            "created_at,updated_at,owner_agent,weight) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("GULI-P3-001", "TEST", "content", "t", "[]", "{}", "{}", "{}", '["x"]',
             "RUNNING", "A01", "2026-01-01T00:00:00+08:00", "2026-01-01T00:00:00+08:00",
             "qingchun", "standard"))
        con.execute("INSERT INTO attempts(attempt_id,task_id,executor,status,exit_code,output_files) "
                    "VALUES('A01','GULI-P3-001','deepseek-api','RUNNING',0,'[]')")
        con.commit()
        taskctl.ledger_append("GULI-P3-001", "A01", "created", "taskctl", {"title": "t"})
        con.close()

    def tearDown(self) -> None:
        taskctl.close_all()
        taskctl.EVIDENCE_ROOT = self._old_ev
        self.tmp.cleanup()

    def _ns(self, **kw):
        from argparse import Namespace
        base = dict(task_id="GULI-P3-001", db=str(self.db), from_agent="主脑", attempt=None)
        base.update(kw)
        return Namespace(**base)

    def test_handoff_roundtrip_and_refuses_double_open(self) -> None:
        taskctl.cmd_handoff(self._ns(to="复核员", reason="等 PASS/REJECT", prompt=False))
        events = [e["event"] for e in taskctl.ledger_read("GULI-P3-001", "A01")]
        self.assertIn("handoff", events)
        con = taskctl.connect(self.db)
        self.assertEqual(taskctl.current_handoff(con, "GULI-P3-001")["to_agent"], "复核员")
        with self.assertRaises(SystemExit):
            taskctl.open_handoff(con, "GULI-P3-001", "复核员")
        h = taskctl.close_handoff(con, "GULI-P3-001", "pass", "PASS")
        self.assertEqual(h["result"], "pass")
        self.assertIsNone(taskctl.current_handoff(con, "GULI-P3-001"))
        last = taskctl.ledger_read("GULI-P3-001", "A01")[-1]
        self.assertEqual(last["event"], "handback")
        self.assertEqual(last["data"]["result"], "pass")
        con.close()

    def test_board_and_idle_show_waiting(self) -> None:
        import contextlib, io
        con = taskctl.connect(self.db)
        taskctl.open_handoff(con, "GULI-P3-001", "复核员", "等判定")
        con.close()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            taskctl.cmd_board(self._ns(project="TEST", all=False))
        self.assertIn("等复核员", out.getvalue())
        con = taskctl.connect(self.db)
        con.execute("UPDATE handoffs SET opened_at=? WHERE task_id=?",
                    ("2020-01-01T00:00:00+08:00", "GULI-P3-001"))
        con.commit()
        con.close()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = taskctl.cmd_idle(self._ns(project="TEST", all=False, minutes=30, note_ledger=False))
        self.assertEqual(rc, 2)
        self.assertIn("等 复核员", out.getvalue())

    def test_fail_kind_is_recorded(self) -> None:
        taskctl.cmd_fail(self._ns(kind="provider", note="MALFORMED_RESPONSE", attempt=None))
        con = taskctl.connect(self.db)
        row = con.execute("SELECT execution_status FROM tasks WHERE task_id='GULI-P3-001'").fetchone()
        con.close()
        self.assertEqual(row[0], "FAILED")
        rec = [e for e in taskctl.ledger_read("GULI-P3-001", "A01") if e["event"] == "failed"]
        self.assertEqual(rec[-1]["data"]["kind"], "provider")

    def test_seal_copies_bytes_and_guards_waiver(self) -> None:
        reviewed = Path(self.tmp.name) / "审稿.md"
        final = Path(self.tmp.name) / "成品.md"
        prev = Path(self.tmp.name) / "上一稿.md"
        reviewed.write_text("路边就能找到店门。", encoding="utf-8")
        prev.write_text("路边就能找到店门，不用绕。", encoding="utf-8")
        taskctl.cmd_seal(self._ns(src=str(reviewed), dst=str(final), prev=None,
                                 waive_rereview=False, waive_reason="", attempt=None, register=False))
        self.assertEqual(final.read_bytes(), reviewed.read_bytes())
        final.unlink()
        taskctl.cmd_seal(self._ns(src=str(reviewed), dst=str(final), prev=str(prev),
                                 waive_rereview=True, waive_reason="删「，不用绕」",
                                 attempt=None, register=False))
        sealed = [e for e in taskctl.ledger_read("GULI-P3-001", "A01") if e["event"] == "sealed"]
        self.assertEqual(sealed[-1]["data"]["diff"]["added_chars"], 0)
        self.assertEqual(sealed[-1]["data"]["diff"]["deleted_chars"], 4)
        added = Path(self.tmp.name) / "加了字.md"
        added.write_text("路边就能找到店门，还很好找。", encoding="utf-8")
        with self.assertRaises(SystemExit):
            taskctl.cmd_seal(self._ns(src=str(added), dst=str(final), prev=str(prev),
                                     waive_rereview=True, waive_reason="删字",
                                     attempt=None, register=False))


class ChecksTest(unittest.TestCase):
    """机器可判定验收项：字数、原文、禁区。"""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ev = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run(self, spec: dict, text: str) -> tuple[list[str], list[str]]:
        (self.ev / spec["file"]).write_text(text, encoding="utf-8")
        probs: list[str] = []
        notes = taskctl.run_checks({"checks": [spec]}, self.ev, probs)
        return probs, notes

    def test_char_count_lines_prefix_ignores_label_and_punctuation(self) -> None:
        spec = {"type": "char_count", "file": "a.md", "min": 4, "max": 6,
                "select": {"kind": "lines_prefix", "prefix": "口播："}}
        text = "口播：苹果，五块五。\n"
        probs, notes = self._run(spec, text)
        self.assertEqual(probs, [])
        self.assertTrue(any("= 5 字" in n for n in notes), notes)
        probs, _ = self._run(spec, "口播：苹果香蕉橘子橙子。\n")
        self.assertTrue(any("字数 8" in p for p in probs), probs)

    def test_char_count_blocks_each_body(self) -> None:
        spec = {"type": "char_count", "file": "b.md", "min": 2, "max": 4,
                "select": {"kind": "blocks_after_heading", "prefix": "**【朋友圈"}}
        text = "**【朋友圈 · 第 1 条】**\n三块。\n\n**【朋友圈 · 第 2 条】**\n苹果香蕉橘子橙子。\n"
        probs, _ = self._run(spec, text)
        self.assertTrue(any("第 2 条" in p or "第 2" in p for p in probs), probs)

    def test_section_between_and_literal(self) -> None:
        spec = {"type": "char_count", "file": "c.md", "min": 3, "max": 5,
                "select": {"kind": "section_between", "start": "正文：", "end": "#标签"}}
        probs, _ = self._run(spec, "标题：短\n正文：苹果五块。\n#标签\n")
        self.assertEqual(probs, [])
        probs, _ = self._run({"type": "require_literal", "file": "c.md",
                              "values": ["百盛小区南 80 米路西"]},
                             "地址：百盛小区南八十米路西")
        self.assertTrue(any("缺原文" in p for p in probs), probs)

    def test_forbidden_pattern_catches_price(self) -> None:
        probs, _ = self._run({"type": "forbidden_pattern", "file": "d.md",
                              "patterns": [r"\d+\s*元", r"买一送一"]},
                             "苹果 5 元一斤，买一送一")
        self.assertEqual(len(probs), 2, probs)


class ImportedVerifyTest(unittest.TestCase):
    """补档单：没有 pid/console.log，也要能按来源与副本指纹核验。"""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self._old_ev = taskctl.EVIDENCE_ROOT
        taskctl.EVIDENCE_ROOT = Path(self.tmp.name) / "evidence"
        self.db = Path(self.tmp.name) / "imp.db"
        self.input = Path(self.tmp.name) / "fact.md"
        self.input.write_text("事实源", encoding="utf-8")
        self.src = Path(self.tmp.name) / "origin.md"
        self.src.write_text("成品正文", encoding="utf-8")
        self.ev = taskctl.evidence_dir("GULI-IMP-001", "A01")
        (self.ev / "out").mkdir(parents=True, exist_ok=True)
        self.copy = self.ev / "out" / "成品.md"
        self.copy.write_bytes(self.src.read_bytes())
        self.sha = taskctl.sha256_file(self.copy)
        con = taskctl.connect(self.db)
        taskctl.init_db(con)
        con.execute(
            "INSERT INTO tasks(task_id,project_id,task_type,title,input_files,input_hashes,"
            "allowed_scope,forbidden_scope,acceptance_criteria,execution_status,attempt_id,"
            "created_at,updated_at,owner_agent,weight,review_required) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("GULI-IMP-001", "TEST", "content", "t", json.dumps([str(self.input)]),
             json.dumps({str(self.input): taskctl.sha256_file(self.input)}), "{}", "{}",
             '["x"]', "COMPLETED", "A01", "2026-01-01T00:00:00+08:00",
             "2026-01-01T00:00:00+08:00", "qingchun", "standard", 1))
        con.execute("INSERT INTO attempts(attempt_id,task_id,executor,status,exit_code,"
                    "output_files,output_hashes) VALUES('A01','GULI-IMP-001','minimax-api',"
                    "'COMPLETED',NULL,?,?)",
                    (json.dumps([str(self.copy)]), json.dumps({str(self.copy): self.sha})))
        con.commit()
        con.close()
        taskctl.ledger_append("GULI-IMP-001", "A01", "attached", "attach", {"files": [{
            "copy": str(self.copy), "origin": str(self.src),
            "sha256": self.sha, "origin_sha256": self.sha}]})
        (self.ev / "review.json").write_text(json.dumps({
            "verdict": "PASS", "reviewer": "复核员",
            "reviewed_files": [{"path": str(self.copy), "sha256": self.sha}]},
            ensure_ascii=False), encoding="utf-8")

    def tearDown(self) -> None:
        taskctl.close_all()
        taskctl.EVIDENCE_ROOT = self._old_ev
        self.tmp.cleanup()

    def test_verify_accepts_imported_with_matching_origin(self) -> None:
        from argparse import Namespace
        code = taskctl.cmd_verify(Namespace(task_id="GULI-IMP-001", db=str(self.db)))
        self.assertEqual(code, 0)
        con = taskctl.connect(self.db)
        status = con.execute("SELECT execution_status FROM tasks WHERE task_id='GULI-IMP-001'").fetchone()[0]
        con.close()
        self.assertEqual(status, "VERIFIED")

    def test_verify_rejects_tampered_copy(self) -> None:
        from argparse import Namespace
        self.copy.write_text("成品正文被改", encoding="utf-8")
        code = taskctl.cmd_verify(Namespace(task_id="GULI-IMP-001", db=str(self.db)))
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
