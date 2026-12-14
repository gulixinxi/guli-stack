#!/usr/bin/env python3
"""工作树、上下文管家、记忆分层、阶段目标的离线测试。

运行：python -B -m unittest -v tests.test_flow_tools
"""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import taskctl  # noqa: E402


def add_task(con: sqlite3.Connection, task_id: str, status: str = "PENDING") -> None:
    con.execute(
        "INSERT INTO tasks(task_id,project_id,task_type,title,assigned_agent,executor,"
        "input_files,input_hashes,allowed_scope,forbidden_scope,acceptance_criteria,"
        "execution_status,approval_status,attempt_id,checks,depends_on,weight,created_at,updated_at,owner_agent) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (task_id, "TEST", "content", "测试单", "谷粒·执行01", "mock",
         json.dumps([]), json.dumps([]), json.dumps([]), json.dumps([]),
         json.dumps(["地址一字不差", "无价格数字"]), status, "none", "A01",
         json.dumps([]), json.dumps([]), "standard", taskctl.now(), taskctl.now(), "qingchun"),
    )
    con.commit()


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "factory.db"
        self._old = (taskctl.EVIDENCE_ROOT, taskctl.CONTEXT_ROOT, taskctl.MEMORY_ROOT)
        taskctl.EVIDENCE_ROOT = Path(self.tmp.name) / "evidence"
        taskctl.CONTEXT_ROOT = Path(self.tmp.name) / "context"
        taskctl.MEMORY_ROOT = Path(self.tmp.name) / "memory"
        self.con = taskctl.connect(self.db)
        taskctl.init_db(self.con)

    def tearDown(self) -> None:
        self.con.close()
        taskctl.close_all()
        taskctl.EVIDENCE_ROOT, taskctl.CONTEXT_ROOT, taskctl.MEMORY_ROOT = self._old
        self.tmp.cleanup()

    def cli(self, *argv: str):
        args = taskctl.build_parser().parse_args(["--db", str(self.db), *argv])
        return args.func(args)


class WorkTreeTest(Base):
    def test_child_result_returns_to_parent(self) -> None:
        add_task(self.con, "GULI-TEST-001", "RUNNING")
        self.cli("work", "open", "--task", "GULI-TEST-001", "--to", "主脑", "--title", "整单")
        parent = self.con.execute("SELECT id FROM works ORDER BY opened_at LIMIT 1").fetchone()["id"]
        self.cli("work", "open", "--task", "GULI-TEST-001", "--to", "写手",
                 "--title", "初稿", "--parent", parent)
        child = self.con.execute("SELECT id FROM works WHERE parent_id=?", (parent,)).fetchone()["id"]
        self.cli("work", "close", "--work", child, "--result", "pass", "--note", "初稿过")
        row = self.con.execute("SELECT child_result FROM works WHERE id=?", (parent,)).fetchone()
        self.assertEqual(row["child_result"], "pass｜初稿过")

    def test_busy_agent_cannot_take_second_work(self) -> None:
        add_task(self.con, "GULI-TEST-002", "RUNNING")
        self.cli("work", "open", "--task", "GULI-TEST-002", "--to", "写手", "--title", "第一块")
        with self.assertRaises(SystemExit):
            self.cli("work", "open", "--task", "GULI-TEST-002", "--to", "写手", "--title", "第二块")


    def test_parent_with_open_child_cannot_close(self) -> None:
        add_task(self.con, "GULI-TEST-006", "RUNNING")
        self.cli("work", "open", "--task", "GULI-TEST-006", "--to", "主脑", "--title", "整单")
        parent = self.con.execute("SELECT id FROM works WHERE task_id='GULI-TEST-006'").fetchone()["id"]
        self.cli("work", "open", "--task", "GULI-TEST-006", "--to", "写手",
                 "--title", "初稿", "--parent", parent)
        with self.assertRaises(SystemExit):
            self.cli("work", "close", "--work", parent, "--result", "pass")

    def test_multi_child_results_are_kept(self) -> None:
        add_task(self.con, "GULI-TEST-007", "RUNNING")
        self.cli("work", "open", "--task", "GULI-TEST-007", "--to", "主脑", "--title", "整单")
        parent = self.con.execute("SELECT id FROM works WHERE task_id='GULI-TEST-007'").fetchone()["id"]
        for agent, note in (("写手", "初稿过"), ("复核", "机器核验过")):
            self.cli("work", "open", "--task", "GULI-TEST-007", "--to", agent,
                     "--title", agent, "--parent", parent)
            child = self.con.execute("SELECT id FROM works WHERE parent_id=? AND owner_agent=?",
                                     (parent, agent)).fetchone()["id"]
            self.cli("work", "close", "--work", child, "--result", "pass", "--note", note)
        row = self.con.execute("SELECT child_result FROM works WHERE id=?", (parent,)).fetchone()
        self.assertIn("初稿过", row["child_result"])
        self.assertIn("机器核验过", row["child_result"])

    def test_same_owner_cannot_nest_work_under_own_parent(self) -> None:
        add_task(self.con, "GULI-TEST-008", "RUNNING")
        self.cli("work", "open", "--task", "GULI-TEST-008", "--to", "主脑", "--title", "整单")
        parent = self.con.execute("SELECT id FROM works WHERE task_id='GULI-TEST-008'").fetchone()["id"]
        with self.assertRaises(SystemExit):
            self.cli("work", "open", "--task", "GULI-TEST-008", "--to", "主脑",
                     "--title", "自己接子活", "--parent", parent)


class ContextTest(Base):
    def test_checkpoint_and_resume(self) -> None:
        add_task(self.con, "GULI-TEST-003", "COMPLETED")
        args = taskctl.build_parser().parse_args(
            ["--db", str(self.db), "context", "--task", "GULI-TEST-003", "--budget", "80", "--force"])
        self.assertEqual(args.func(args), 0)
        folder = taskctl.CONTEXT_ROOT / "GULI-TEST-003" / "A01"
        self.assertTrue((folder / "checkpoint.json").is_file())
        data = json.loads((folder / "checkpoint.json").read_text(encoding="utf-8"))
        self.assertEqual(data["mode"], "breakpoint")
        self.assertEqual(data["ratio"], round(data["used_chars"] / 80, 3))
        self.cli("resume", "--task", "GULI-TEST-003")

    def test_context_carries_goal_and_child_result(self) -> None:
        add_task(self.con, "GULI-TEST-009", "RUNNING")
        self.cli("goal", "create", "--goal-id", "G-CTX-01", "--project", "TEST",
                 "--name", "首版", "--acceptance", "三件齐全", "--tasks", "GULI-TEST-009")
        self.cli("work", "open", "--task", "GULI-TEST-009", "--to", "主脑", "--title", "整单")
        parent = self.con.execute("SELECT id FROM works WHERE task_id='GULI-TEST-009'").fetchone()["id"]
        self.cli("work", "open", "--task", "GULI-TEST-009", "--to", "写手",
                 "--title", "初稿", "--parent", parent)
        child = self.con.execute("SELECT id FROM works WHERE parent_id=? AND owner_agent='写手'",
                                 (parent,)).fetchone()["id"]
        self.cli("work", "close", "--work", child, "--result", "pass", "--note", "初稿过")
        task = taskctl.get_task(self.con, "GULI-TEST-009")
        text = taskctl.context_pack(self.con, task, None, 2000)
        self.assertIn("G-CTX-01", text)
        self.assertIn("初稿过", text)
        args = taskctl.build_parser().parse_args(
            ["--db", str(self.db), "context", "--task", "GULI-TEST-009", "--budget", "80", "--force"])
        args.func(args)
        data = json.loads((taskctl.CONTEXT_ROOT / "GULI-TEST-009" / "A01" / "checkpoint.json")
                          .read_text(encoding="utf-8"))
        self.assertIn("work", data["open_items"][0])


class MemoryTest(Base):
    def test_layers_and_journal(self) -> None:
        self.cli("memory", "add", "--layer", "team", "--text", "地址统一写百盛小区南 80 米路西",
                 "--reason", "事实源")
        self.cli("memory", "add", "--layer", "project", "--project", "LOCAL",
                 "--topic", "价格口径", "--text", "价格只写「到店问价」")
        team = taskctl.memory_show("team")
        self.assertIn("百盛小区", team)
        project = taskctl.memory_show("project", "LOCAL")
        self.assertIn("[[价格口径]]", project)
        topic = taskctl.memory_show("project", "LOCAL", topic="价格口径")
        self.assertIn("到店问价", topic)
        journal = (taskctl.MEMORY_ROOT / "journal.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(journal), 2)
        rec = json.loads(journal[0])
        self.assertIn("before_sha", rec["files"][0])
        self.assertIn("after_sha", rec["files"][0])


class GoalTest(Base):
    def test_reported_is_not_done(self) -> None:
        add_task(self.con, "GULI-TEST-004", "PENDING")
        self.cli("goal", "create", "--goal-id", "G-TEST-01", "--project", "TEST",
                 "--name", "首版", "--acceptance", "三件成品齐全", "--tasks", "GULI-TEST-004")
        self.cli("goal", "start", "--goal", "G-TEST-01")
        self.cli("goal", "report", "--goal", "G-TEST-01", "--evidence", "out/成品.md")
        g = self.con.execute("SELECT status FROM goals WHERE goal_id='G-TEST-01'").fetchone()
        self.assertEqual(g["status"], "reported")
        with self.assertRaises(SystemExit):
            self.cli("goal", "done", "--goal", "G-TEST-01", "--by", "qingchun", "--evidence", "out/成品.md")

    def test_done_requires_verified_tasks_and_owner(self) -> None:
        add_task(self.con, "GULI-TEST-005", "PENDING")
        self.cli("goal", "create", "--goal-id", "G-TEST-02", "--project", "TEST",
                 "--name", "交付", "--acceptance", "过机器核验", "--tasks", "GULI-TEST-005")
        self.cli("goal", "start", "--goal", "G-TEST-02")
        self.cli("goal", "report", "--goal", "G-TEST-02", "--evidence", "out/成品.md")
        with self.assertRaises(SystemExit):
            self.cli("goal", "done", "--goal", "G-TEST-02", "--by", "写手", "--evidence", "out/成品.md")
        self.con.execute("UPDATE tasks SET execution_status='VERIFIED' WHERE task_id='GULI-TEST-005'")
        self.con.commit()
        self.cli("goal", "done", "--goal", "G-TEST-02", "--by", "qingchun", "--evidence", "out/成品.md")
        g = self.con.execute("SELECT status FROM goals WHERE goal_id='G-TEST-02'").fetchone()
        self.assertEqual(g["status"], "done")

    def test_empty_goal_cannot_be_done(self) -> None:
        self.cli("goal", "create", "--goal-id", "G-TEST-03", "--project", "TEST",
                 "--name", "空阶段", "--acceptance", "没有任务")
        self.cli("goal", "start", "--goal", "G-TEST-03")
        self.cli("goal", "report", "--goal", "G-TEST-03", "--evidence", "out/成品.md")
        with self.assertRaises(SystemExit):
            self.cli("goal", "done", "--goal", "G-TEST-03", "--by", "qingchun", "--evidence", "out/成品.md")


class CliSmokeTest(unittest.TestCase):
    def test_help_renders_percent_literals(self) -> None:
        """argparse help 里的 80% 不能被当成 % 格式化。"""
        help_text = taskctl.build_parser().format_help()
        self.assertIn("80%", help_text)

    def test_sha256_tree_ignores_git_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "a.txt").write_text("a", encoding="utf-8")
            (root / ".git").mkdir()
            (root / ".git" / "HEAD").write_text("ref", encoding="utf-8")
            first = taskctl.sha256_tree(root)
            (root / ".git" / "HEAD").write_text("changed", encoding="utf-8")
            second = taskctl.sha256_tree(root)
            self.assertEqual(first, second)
            (root / "a.txt").write_text("b", encoding="utf-8")
            self.assertNotEqual(first, taskctl.sha256_tree(root))


if __name__ == "__main__":
    unittest.main()
