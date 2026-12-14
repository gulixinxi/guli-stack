#!/usr/bin/env python3
"""工作台写入口的 HTTP 层测试。

覆盖三件容易悄悄坏掉的事：
  1. 写口令与跨站拦得住（不能因为改了别的地方就漏开）；
  2. 表单校验在这里先挡一道，坏输入不进 taskctl；
  3. 状态机的拒绝理由能原样回到页面上（面板不许把「不行」说成「行」）。

运行：python -B -m unittest -v tests.test_workbench_write
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import workbench  # noqa: E402
import taskctl  # noqa: E402

REAL_DB = ROOT / "factory.db"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db = Path(cls.tmp.name) / "factory.db"
        if REAL_DB.is_file():
            shutil.copy2(REAL_DB, cls.db)  # 真账本只读复制：测试绝不写原库
        else:
            con = taskctl.connect(cls.db)
            taskctl.init_db(con)
            con.close()
        cls._old = (workbench.DB, os.environ.get("GULI_EVIDENCE_ROOT"))
        workbench.DB = str(cls.db)
        os.environ["GULI_EVIDENCE_ROOT"] = str(Path(cls.tmp.name) / "evidence")
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), workbench.Handler)
        cls.port = cls.srv.server_address[1]
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.srv.shutdown()
        cls.srv.server_close()
        workbench.DB, old_ev = cls._old
        if old_ev is None:
            os.environ.pop("GULI_EVIDENCE_ROOT", None)
        else:
            os.environ["GULI_EVIDENCE_ROOT"] = old_ev
        cls.tmp.cleanup()

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def post(self, path: str, body, headers: dict | None = None):
        data = json.dumps(body).encode("utf-8")
        hdr = {"Content-Type": "application/json"}
        hdr.update(headers or {})
        req = urllib.request.Request(self.url(path), data=data, headers=hdr, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8")
            try:
                return exc.code, json.loads(raw)
            except ValueError:
                return exc.code, {"raw": raw}

    def token(self) -> str:
        return workbench._token()


class GuardTest(Base):
    """写入口的前置拦截。这些漏一个，面板就变成对任何网页开放的写接口。"""

    def test_page_injects_token(self) -> None:
        with urllib.request.urlopen(self.url("/"), timeout=30) as r:
            html = r.read().decode("utf-8")
        self.assertEqual(r.status, 200)
        self.assertIn(self.token(), html)
        self.assertIn("＋ 拆单", html)

    def test_unknown_route_404(self) -> None:
        code, body = self.post("/api/nope", {"x": 1}, {"X-Guli-Token": self.token()})
        self.assertEqual(code, 404)
        self.assertFalse(body["ok"])

    def test_missing_token_403(self) -> None:
        code, body = self.post("/api/draft", {"project": "GULI-GEO"})
        self.assertEqual(code, 403)
        self.assertIn("口令", body["out"])

    def test_wrong_token_403(self) -> None:
        code, _ = self.post("/api/draft", {"project": "GULI-GEO"}, {"X-Guli-Token": "x" * 32})
        self.assertEqual(code, 403)

    def test_cross_origin_403(self) -> None:
        code, body = self.post("/api/draft", {"project": "GULI-GEO"},
                               {"X-Guli-Token": self.token(), "Origin": "http://evil.example"})
        self.assertEqual(code, 403)
        self.assertIn("跨站", body["out"])


class DraftTest(Base):
    """拆单草稿：标准可以空，但空的只能停在草稿。"""

    def test_bad_task_id_400(self) -> None:
        code, body = self.post("/api/draft", {"project": "GULI-GEO", "task_id": "a b",
                                              "title": "写点东西"}, {"X-Guli-Token": self.token()})
        self.assertEqual(code, 400)
        self.assertFalse(body["ok"])

    def test_short_title_400(self) -> None:
        code, body = self.post("/api/draft", {"project": "GULI-GEO", "task_id": "GULI-GEO-901",
                                              "title": "短"}, {"X-Guli-Token": self.token()})
        self.assertEqual(code, 400)

    def test_empty_criteria_saved_but_cannot_promote(self) -> None:
        h = {"X-Guli-Token": self.token()}
        base = {"project": "GULI-GEO", "task_id": "GULI-GEO-902", "title": "测试草稿不许转正",
                "type": "content", "executor": "mock"}
        code, body = self.post("/api/draft", base, h)
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])
        self.assertIn("待补", body["out"])
        con = sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT count(*) FROM task_drafts WHERE task_id='GULI-GEO-902'")
                         .fetchone()[0], 1)
        self.assertEqual(con.execute("SELECT count(*) FROM tasks WHERE task_id='GULI-GEO-902'")
                         .fetchone()[0], 0)  # 草稿不进工单表
        con.close()
        code, body = self.post("/api/task", base, h)
        self.assertEqual(code, 200)
        self.assertFalse(body["ok"])
        self.assertIn("验收标准还是空的", body["out"])

    def test_drop_only_touches_draft(self) -> None:
        h = {"X-Guli-Token": self.token()}
        self.post("/api/draft", {"project": "GULI-GEO", "task_id": "GULI-GEO-903",
                                 "title": "待删的草稿"}, h)
        code, body = self.post("/api/drop", {"project": "GULI-GEO", "task_id": "GULI-GEO-903"}, h)
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])
        con = sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT count(*) FROM task_drafts WHERE task_id='GULI-GEO-903'")
                         .fetchone()[0], 0)
        con.close()


class StateMachineTest(Base):
    """面板不能绕过状态机：拒绝理由要原样回到页面。"""

    def test_assign_bad_executor_400(self) -> None:
        code, body = self.post("/api/assign", {"task": "GULI-GEO-901", "agent": "执行01",
                                               "executor": "magic"}, {"X-Guli-Token": self.token()})
        self.assertEqual(code, 400)

    def test_assign_agent_required(self) -> None:
        code, _ = self.post("/api/assign", {"task": "GULI-GEO-901", "executor": "mock"},
                            {"X-Guli-Token": self.token()})
        self.assertEqual(code, 400)

    def test_verify_on_wrong_state_reports_reason(self) -> None:
        code, body = self.post("/api/verify", {"task": "GULI-GEO-001"},
                               {"X-Guli-Token": self.token()})
        self.assertEqual(code, 200)          # 走通了，但业务上被拒
        self.assertFalse(body["ok"])
        self.assertIn("只有 COMPLETED 才能 verify", body["out"])

    def test_approve_on_already_signed_reports_reason(self) -> None:
        code, body = self.post("/api/approve", {"task": "GULI-GEO-001"},
                               {"X-Guli-Token": self.token()})
        self.assertEqual(code, 200)
        self.assertFalse(body["ok"])
        self.assertIn("只有 VERIFIED 才能审批", body["out"])


if __name__ == "__main__":
    unittest.main()