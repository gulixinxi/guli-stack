#!/usr/bin/env python3
"""协议与状态机的单元/集成测试（全部本地、离线、mock 执行器）。

运行：python -B -m unittest -v tests.test_protocol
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

GOOD_CSV = "item,qty\napple,5\npear,1\n"
BAD_CSV = "item,qty\napple,5\npear,not-a-number\n"

CONTRACT_BODY = """# 项目合同：{project}

## 目标

给测试用的最小项目合同，验证建单前的合同闸门确实拦得住。

## 成功判定

- 建单能通过

## 不做

- 不碰生产库，不对外发文

## 负责人

- Owner：qingchun
"""


class ProtocolTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        base = Path(self.tmp.name)
        self.db = base / "t.db"
        self.ev = base / "evidence"
        taskctl.EVIDENCE_ROOT = self.ev
        taskctl.PROJECTS_ROOT = base / "projects"
        taskctl.TEAMS_ROOT = base / "teams"
        self.inputs = base / "in"
        self.inputs.mkdir()
        self.csv = self.inputs / "orders.csv"
        self.csv.write_text(GOOD_CSV, encoding="utf-8")
        self.write_contract("TEST")

    def write_contract(self, project: str, body: str | None = None) -> Path:
        p = taskctl.contract_path(project)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body or CONTRACT_BODY.format(project=project), encoding="utf-8")
        return p

    def tearDown(self) -> None:
        self.tmp.cleanup()

    # ------------------------------------------------------------ helpers
    def run_cli(self, *args: str, expect_exit: bool = False) -> int:
        argv = ["--db", str(self.db), *args]
        if expect_exit:
            with self.assertRaises(SystemExit) as ctx:
                taskctl.main(argv)
            code = ctx.exception.code
            return code if isinstance(code, int) else 1
        return taskctl.main(argv)
        return taskctl.main(argv)

    def create(self, task_id: str = "GULI-TEST-001", csv: Path | None = None) -> None:
        self.run_cli(
            "create", "--task-id", task_id, "--project", "TEST", "--type", "code",
            "--title", "mock e2e", "--agent", "tester", "--executor", "mock",
            "--inputs", str(csv or self.csv),
            "--criteria", "summary.json 里 qty_grand_total=6.0",
            "--allow", str(self.inputs.parent), "--forbid", "/nonexistent",
        )

    def to_running(self, task_id: str = "GULI-TEST-001") -> None:
        self.run_cli("assign", "--task", task_id, "--agent", "tester", "--executor", "mock")
        self.run_cli("run", "--task", task_id)

    def to_completed(self, task_id: str = "GULI-TEST-001") -> None:
        self.to_running(task_id)
        self.run_cli("complete", "--task", task_id)

    def to_verified(self, task_id: str = "GULI-TEST-001") -> None:
        self.to_completed(task_id)
        self.run_cli("verify", "--task", task_id)

    def show(self, task_id: str = "GULI-TEST-001") -> dict:
        con = taskctl.connect(self.db)
        task = taskctl.get_task(con, task_id)
        attempt = taskctl.get_attempt(con, task_id)
        con.close()
        return {"task": task, "attempt": attempt}

    # ------------------------------------------------------------ tests
    def test_01_full_lifecycle_to_owner_approved(self):
        self.create()
        self.run_cli("assign", "--task", "GULI-TEST-001", "--agent", "tester", "--executor", "mock")
        self.run_cli("run", "--task", "GULI-TEST-001")
        self.assertEqual(self.show()["task"]["execution_status"], "RUNNING")
        self.run_cli("complete", "--task", "GULI-TEST-001")
        self.run_cli("verify", "--task", "GULI-TEST-001")
        self.assertEqual(self.show()["task"]["execution_status"], "VERIFIED")
        self.run_cli("approve", "--task", "GULI-TEST-001", "--by", "qingchun", "--note", "ok")
        state = self.show()
        self.assertEqual(state["task"]["execution_status"], "OWNER_APPROVED")
        self.assertEqual(state["task"]["approval_status"], "approved")
        self.assertEqual(state["attempt"]["exit_code"], 0)
        self.assertEqual(len(state["attempt"]["output_hashes"]), 2)
        self.assertTrue(state["attempt"]["observed_identity"]["machine_fp"])

    def test_02_duplicate_task_id_rejected(self):
        self.create()
        code = self.run_cli(
            "create", "--task-id", "GULI-TEST-001", "--project", "TEST", "--type", "code",
            "--title", "dup", "--agent", "tester", "--executor", "mock",
            "--inputs", str(self.csv), "--criteria", "x",
            expect_exit=True,
        )
        self.assertNotEqual(code, 0)

    def test_03_approve_before_verify_rejected(self):
        self.create()
        self.to_completed()
        code = self.run_cli("approve", "--task", "GULI-TEST-001", "--by", "qingchun", expect_exit=True)
        self.assertNotEqual(code, 0)

    def test_04_only_owner_can_approve(self):
        self.create()
        self.to_verified()
        code = self.run_cli("approve", "--task", "GULI-TEST-001", "--by", "codex", expect_exit=True)
        self.assertNotEqual(code, 0)
        self.assertEqual(self.show()["task"]["execution_status"], "VERIFIED")

    def test_05_input_drift_detected_by_verify(self):
        self.create()
        self.to_completed()
        self.csv.write_text("item,qty\napple,5\npear,2\n", encoding="utf-8")
        code = self.run_cli("verify", "--task", "GULI-TEST-001")
        self.assertEqual(code, 1)
        self.assertEqual(self.show()["task"]["execution_status"], "COMPLETED")

    def test_06_output_tamper_blocks_complete(self):
        self.create()
        self.to_running()
        attempt = self.show()["attempt"]
        target = Path(next(iter(attempt["output_hashes"])))
        target.write_text("tampered", encoding="utf-8")
        code = self.run_cli("complete", "--task", "GULI-TEST-001", expect_exit=True)
        self.assertNotEqual(code, 0)

    def test_07_retry_creates_new_attempt_and_keeps_old(self):
        self.create()
        self.to_running()
        con = taskctl.connect(self.db)
        con.execute("UPDATE attempts SET exit_code=1 WHERE task_id=?", ("GULI-TEST-001",))
        con.commit()
        con.close()
        # 直接用失败路径进入 FAILED
        self.run_cli("cancel", "--task", "GULI-TEST-001")  # 先证明 cancel 可用
        con = taskctl.connect(self.db)
        con.execute("UPDATE tasks SET execution_status='FAILED' WHERE task_id=?", ("GULI-TEST-001",))
        con.commit()
        con.close()
        self.run_cli("retry", "--task", "GULI-TEST-001")
        con = taskctl.connect(self.db)
        n = con.execute("SELECT COUNT(*) FROM attempts WHERE task_id=?", ("GULI-TEST-001",)).fetchone()[0]
        con.close()
        self.assertEqual(n, 2)
        self.assertEqual(self.show()["task"]["attempt_id"], "A02")

    def test_08_forbidden_scope_blocks_create(self):
        code = self.run_cli(
            "create", "--task-id", "GULI-TEST-002", "--project", "TEST", "--type", "code",
            "--title", "forbidden", "--agent", "tester", "--executor", "mock",
            "--inputs", str(self.csv), "--criteria", "x",
            "--forbid", str(self.inputs), expect_exit=True,
        )
        self.assertNotEqual(code, 0)

    def test_09_executor_failure_marks_task_failed(self):
        bad = self.inputs / "bad.csv"
        bad.write_text(BAD_CSV, encoding="utf-8")
        self.create("GULI-TEST-003", bad)
        self.run_cli("assign", "--task", "GULI-TEST-003", "--agent", "tester", "--executor", "mock")
        code = self.run_cli("run", "--task", "GULI-TEST-003")
        self.assertEqual(code, 1)
        self.assertEqual(self.show("GULI-TEST-003")["task"]["execution_status"], "FAILED")

    def test_10_manual_receipt_blocks_verify(self):
        self.create()
        self.to_completed()
        ev = Path(self.show()["attempt"]["evidence_dir"]) / "result.json"
        data = json.loads(ev.read_text(encoding="utf-8"))
        data["source"] = "manual-transcription"
        ev.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        code = self.run_cli("verify", "--task", "GULI-TEST-001")
        self.assertEqual(code, 1)

    def test_11_evidence_files_present(self):
        self.create()
        self.to_running()
        ev = Path(self.show()["attempt"]["evidence_dir"])
        for name in ("request.json", "console.log", "result.json"):
            self.assertTrue((ev / name).is_file(), name)


    # ------------------------------------------------------------ M3: checks / mcp-relay
    def _create_with_checks(self, task_id: str, value: float, executor: str = "mock",
                            file: str = "work/summary.json", field: str = "qty_grand_total") -> str:
        self.run_cli(
            "create", "--task-id", task_id, "--project", "TEST", "--type", "code",
            "--title", "checks", "--agent", "tester", "--executor", executor,
            "--inputs", str(self.csv), "--criteria", "机器校验",
            "--allow", str(self.inputs.parent),
            "--check", json.dumps({"type": "json_equals", "file": file,
                                   "field": field, "value": value}),
        )
        return task_id

    def test_12_checks_pass_and_fail(self):
        self._create_with_checks("GULI-TEST-010", 6.0)
        self.to_verified("GULI-TEST-010")
        self.assertEqual(self.show("GULI-TEST-010")["task"]["execution_status"], "VERIFIED")

        self._create_with_checks("GULI-TEST-011", 99.0)
        self.to_completed("GULI-TEST-011")
        code = self.run_cli("verify", "--task", "GULI-TEST-011")
        self.assertEqual(code, 1)
        self.assertEqual(self.show("GULI-TEST-011")["task"]["execution_status"], "COMPLETED")

    def _fake_relay(self, task_id: str, reply_text: str) -> Path:
        ev = self.show(task_id)["attempt"].get("evidence_dir")
        if not ev:
            ev = str(taskctl.evidence_dir(task_id, "A01"))
            con = taskctl.connect(self.db)
            con.execute("UPDATE attempts SET evidence_dir=? WHERE task_id=?", (ev, task_id))
            con.commit()
            con.close()
        ev = Path(ev)
        (ev / "mcp").mkdir(parents=True, exist_ok=True)
        (ev / "mcp" / "prompt.txt").write_text("prompt", encoding="utf-8")
        (ev / "mcp" / "send.json").write_text(json.dumps({"payload": {"sent": True}}), encoding="utf-8")
        (ev / "request.json").write_text(json.dumps({"task_id": task_id, "prompt": "prompt"},
                                                    ensure_ascii=False), encoding="utf-8")
        relay = {"task_id": task_id, "attempt_id": "A01", "group": "GULI-PILOT-001 隔离试点",
                 "sent_at": "2026-11-25T10:00:00+08:00", "reply_at": "2026-11-25T10:00:06+08:00",
                 "reply_from": "试点审查", "reply_text": reply_text, "after": 1,
                 "endpoint": "http://127.0.0.1:8797/mcp", "token_fp": "ce751620ba0c005e"}
        (ev / "relay.json").write_text(json.dumps(relay, ensure_ascii=False), encoding="utf-8")
        return ev

    def test_13_mcp_relay_flow_to_verified(self):
        self._create_with_checks("GULI-TEST-012", 7.0, executor="minimax",
                                 file="result_from_executor.json", field="qty_total")
        self.run_cli("assign", "--task", "GULI-TEST-012", "--agent", "tester", "--executor", "minimax")
        self.run_cli("accept", "--task", "GULI-TEST-012")
        con = taskctl.connect(self.db)
        taskctl.set_status(con, "GULI-TEST-012", "RUNNING", "test", "simulated dispatch")
        con.close()
        self._fake_relay("GULI-TEST-012", "```json\n{\"task_id\": \"GULI-TEST-012\", \"qty_total\": 7}\n```")
        self.run_cli("complete", "--task", "GULI-TEST-012", "--relay")
        code = self.run_cli("verify", "--task", "GULI-TEST-012")
        self.assertEqual(code, 0)
        state = self.show("GULI-TEST-012")
        self.assertEqual(state["task"]["execution_status"], "VERIFIED")
        self.assertEqual(state["attempt"]["observed_identity"]["observer"], "factory-relay")

    def test_14_mcp_relay_without_transport_evidence_fails(self):
        self._create_with_checks("GULI-TEST-013", 7.0, executor="minimax",
                                 file="result_from_executor.json", field="qty_total")
        self.run_cli("assign", "--task", "GULI-TEST-013", "--agent", "tester", "--executor", "minimax")
        self.run_cli("accept", "--task", "GULI-TEST-013")
        con = taskctl.connect(self.db)
        taskctl.set_status(con, "GULI-TEST-013", "RUNNING", "test", "simulated dispatch")
        con.close()
        ev = self._fake_relay("GULI-TEST-013", "{\"task_id\": \"GULI-TEST-013\", \"qty_total\": 7}")
        (ev / "mcp" / "prompt.txt").unlink()
        self.run_cli("complete", "--task", "GULI-TEST-013", "--relay")
        code = self.run_cli("verify", "--task", "GULI-TEST-013")
        self.assertEqual(code, 1)


    def test_15_bot_executor_rejected_by_local_run(self):
        self.run_cli(
            "create", "--task-id", "GULI-TEST-014", "--project", "TEST", "--type", "code",
            "--title", "bot executor", "--agent", "tester", "--executor", "minimax",
            "--inputs", str(self.csv), "--criteria", "x", "--allow", str(self.inputs.parent),
        )
        self.run_cli("assign", "--task", "GULI-TEST-014", "--agent", "tester", "--executor", "minimax")
        code = self.run_cli("run", "--task", "GULI-TEST-014", expect_exit=True)
        self.assertNotEqual(code, 0)
        self.assertNotEqual(self.show("GULI-TEST-014")["task"]["execution_status"], "RUNNING")

    # ------------------------------------------------------------ 闸门1 项目合同
    def test_16_create_requires_contract(self):
        taskctl.contract_path("TEST").unlink()
        code = self.run_cli(
            "create", "--task-id", "GULI-TEST-015", "--project", "TEST", "--type", "code",
            "--title", "no contract", "--agent", "tester", "--executor", "mock",
            "--inputs", str(self.csv), "--criteria", "x", expect_exit=True,
        )
        self.assertNotEqual(code, 0)

        # 生成模板只是模板，仍是空的，必须拦住
        self.run_cli("contract", "--project", "TEST")
        code = self.run_cli(
            "create", "--task-id", "GULI-TEST-015", "--project", "TEST", "--type", "code",
            "--title", "template only", "--agent", "tester", "--executor", "mock",
            "--inputs", str(self.csv), "--criteria", "x", expect_exit=True,
        )
        self.assertNotEqual(code, 0)

        self.write_contract("TEST")
        self.run_cli(
            "create", "--task-id", "GULI-TEST-015", "--project", "TEST", "--type", "code",
            "--title", "filled contract", "--agent", "tester", "--executor", "mock",
            "--inputs", str(self.csv), "--criteria", "x", "--allow", str(self.inputs.parent),
        )
        self.assertEqual(self.show("GULI-TEST-015")["task"]["execution_status"], "PENDING")

    def test_17_no_contract_flag_is_recorded(self):
        taskctl.contract_path("TEST").unlink()
        self.run_cli(
            "create", "--task-id", "GULI-TEST-016", "--project", "TEST", "--type", "code",
            "--title", "skip contract", "--agent", "tester", "--executor", "mock",
            "--inputs", str(self.csv), "--criteria", "x", "--no-contract",
        )
        con = taskctl.connect(self.db)
        notes = [r[0] for r in con.execute(
            "SELECT note FROM events WHERE task_id=?", ("GULI-TEST-016",)).fetchall()]
        con.close()
        self.assertTrue(any("SKIPPED" in (n or "") for n in notes))

    # ------------------------------------------------------------ 闸门6 独立复审
    def _create_with_review(self, task_id: str) -> None:
        self.run_cli(
            "create", "--task-id", task_id, "--project", "TEST", "--type", "code",
            "--title", "review gate", "--agent", "tester", "--executor", "mock",
            "--inputs", str(self.csv), "--criteria", "summary.json 存在",
            "--allow", str(self.inputs.parent), "--review",
        )
        self.to_completed(task_id)

    def test_18_review_required_blocks_verify_until_pass(self):
        self._create_with_review("GULI-TEST-017")
        code = self.run_cli("verify", "--task", "GULI-TEST-017")
        self.assertEqual(code, 1)
        self.assertEqual(self.show("GULI-TEST-017")["task"]["execution_status"], "COMPLETED")

        con = taskctl.connect(self.db)
        task = taskctl.get_task(con, "GULI-TEST-017")
        taskctl.apply_review(con, task, "PASS", ["对照验收标准逐条一致"], "试点审查", "MiniMax-M3.1-Flash")
        con.close()
        # 直接调 apply_review 不等于有 review.json，verify 仍应拦住
        code = self.run_cli("verify", "--task", "GULI-TEST-017")
        self.assertEqual(code, 1)

        ev = Path(self.show("GULI-TEST-017")["attempt"]["evidence_dir"])
        (ev / "review.json").write_text(json.dumps({
            "task_id": "GULI-TEST-017", "attempt_id": "A01", "reviewer": "试点审查",
            "reviewer_model": "MiniMax-M3.1-Flash", "verdict": "PASS",
            "reasons": ["ok"], "checked": ["criteria"],
        }, ensure_ascii=False), encoding="utf-8")
        code = self.run_cli("verify", "--task", "GULI-TEST-017")
        self.assertEqual(code, 0)
        self.assertEqual(self.show("GULI-TEST-017")["task"]["execution_status"], "VERIFIED")

    def test_19_review_reject_blocks_verify(self):
        self._create_with_review("GULI-TEST-018")
        ev = Path(self.show("GULI-TEST-018")["attempt"]["evidence_dir"])
        (ev / "review.json").write_text(json.dumps({
            "task_id": "GULI-TEST-018", "attempt_id": "A01", "reviewer": "试点审查",
            "reviewer_model": "MiniMax-M3.1-Flash", "verdict": "REJECT",
            "reasons": ["交付物与验收标准不符"], "checked": [],
        }, ensure_ascii=False), encoding="utf-8")
        code = self.run_cli("verify", "--task", "GULI-TEST-018")
        self.assertEqual(code, 1)

    def test_20_review_by_same_agent_or_same_model_blocked(self):
        self._create_with_review("GULI-TEST-019")
        ev = Path(self.show("GULI-TEST-019")["attempt"]["evidence_dir"])
        (ev / "review.json").write_text(json.dumps({
            "task_id": "GULI-TEST-019", "attempt_id": "A01", "reviewer": "tester",
            "reviewer_model": "mock", "verdict": "PASS", "reasons": ["self review"],
        }, ensure_ascii=False), encoding="utf-8")
        code = self.run_cli("verify", "--task", "GULI-TEST-019")
        self.assertEqual(code, 1)

    # ------------------------------------------------------------ PRD 收件口
    FULL_PRD = """# PRD：示例门店官网

## 目标

给一家汽修门店做一页式展示站，让顾客能一眼看到位置、项目和电话并直接联系。

## 受众

本地车主，手机访问为主。

## 交付清单

- 首页：门店照片、主营业务、价格区间
- 联系页块：电话、微信、地址、地图链接

## 语言与地区

中文单语，山东潍坊地区。

## 不做

- 不做在线支付，不做会员系统，不做后台管理

## 验收标准

- 手机宽度下不横向溢出，电话可一键拨号，页面能离线打开

## 素材与联系方式

门店照片由店主提供，电话 000-0000000，地址示例路 1 号。

## 上线与维护

先用本地文件交付，域名与备案由店主自行办理，内容每季度更新一次。
"""

    def test_21_prd_template_and_incomplete_rejected(self):
        code = self.run_cli("prd", "--template", "--out", str(Path(self.tmp.name) / "PRD_TEMPLATE.md"))
        self.assertEqual(code, 0)
        code = self.run_cli("prd", "--project", "SITE", "--text", "# x\n\n## 目标\n做个站\n")
        self.assertEqual(code, 1)

    def test_22_full_prd_drafts_contract_and_allows_create(self):
        taskctl.contract_path("SITE").unlink(missing_ok=True)
        code = self.run_cli("prd", "--project", "SITE", "--text", self.FULL_PRD)
        self.assertEqual(code, 0)
        cp = taskctl.contract_path("SITE")
        self.assertTrue(cp.is_file())
        self.assertEqual(taskctl.contract_problems("SITE"), [])
        self.run_cli(
            "create", "--task-id", "GULI-SITE-001", "--project", "SITE", "--type", "design",
            "--title", "门店一页站", "--agent", "tester", "--executor", "mock",
            "--inputs", str(self.csv), "--criteria", "页面能打开", "--allow", str(self.inputs.parent),
        )
        self.assertEqual(self.show("GULI-SITE-001")["task"]["execution_status"], "PENDING")

    # ------------------------------------------------------------ 队伍卡
    TEAM_OK = """# 队伍卡：SITE

## 队员

| 位置 | 名称 | 模型 | 权限 | 只做什么 | 明确不做 |
|---|---|---|---|---|---|
| 队长 | 工厂主控 | deepseek-account/deepseek-flash | 只读 | 拆单指派 | 不改状态 |
| 执行 | 谷粒DeepSeek直连 | deepseek-api/deepseek-flash | 可写 | 出产物 | 不越范围 |
| 审查 | 试点审查 | minimax-api/MiniMax-M3.1-Flash | 只读 | 判PASS | 不补实现 |
"""

    def test_23_team_card_init_and_incomplete_rejected(self):
        code = self.run_cli("team", "--project", "SITE", "--init")
        self.assertEqual(code, 0)
        code = self.run_cli("team", "--project", "SITE")  # 模板空行 → 不合规
        self.assertEqual(code, 1)

    def test_24_team_card_same_model_blocked(self):
        p = taskctl.team_path("SITE")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(self.TEAM_OK, encoding="utf-8")
        self.assertEqual(self.run_cli("team", "--project", "SITE"), 0)
        p.write_text(self.TEAM_OK.replace(
            "| 审查 | 试点审查 | minimax-api/MiniMax-M3.1-Flash |",
            "| 审查 | 试点审查 | deepseek-account/deepseek-flash |"), encoding="utf-8")
        self.assertEqual(self.run_cli("team", "--project", "SITE"), 1)

    def test_25_minimax_api_executor_registered(self):
        self.assertIn("minimax-api", taskctl.EXECUTOR_SCRIPTS)
        script = ROOT / "scripts" / taskctl.EXECUTOR_SCRIPTS["minimax-api"]
        self.assertTrue(script.is_file(), f"执行器脚本缺失: {script}")
        text = script.read_text(encoding="utf-8")
        self.assertIn("api.minimaxi.com", text)
        self.assertNotIn('"thinking"', text, "MiniMax 不接受 thinking 参数（实测 400）")

    def test_26_dependency_blocks_run_until_upstream_verified(self):
        """召集的前置：被依赖的单没过 verify，下游不许开跑。"""
        self.create("GULI-TEST-020")
        self.run_cli(
            "create", "--task-id", "GULI-TEST-021", "--project", "TEST", "--type", "code",
            "--title", "downstream", "--agent", "tester", "--executor", "mock",
            "--inputs", str(self.csv), "--criteria", "x", "--allow", str(self.inputs.parent),
            "--depends-on", "GULI-TEST-020",
        )
        self.run_cli("assign", "--task", "GULI-TEST-021", "--agent", "tester", "--executor", "mock")
        code = self.run_cli("run", "--task", "GULI-TEST-021", expect_exit=True)
        self.assertNotEqual(code, 0)
        self.assertEqual(self.show("GULI-TEST-021")["task"]["execution_status"], "ASSIGNED")

        self.to_verified("GULI-TEST-020")
        code = self.run_cli("run", "--task", "GULI-TEST-021")
        self.assertEqual(code, 0)
        self.assertEqual(self.show("GULI-TEST-021")["task"]["execution_status"], "RUNNING")


    def test_27_plan_budget_blocks_oversized_squad(self):
        """预算闸：单数超上限，在建单之前就停，不做事后补救。"""
        plan = {"project": "TEST", "budget": {"max_tasks": 1},
                "tasks": [{"task_id": "GULI-TEST-030", "title": "a", "criteria": ["x"]},
                          {"task_id": "GULI-TEST-031", "title": "b", "criteria": ["x"]}]}
        with self.assertRaises(SystemExit):
            taskctl.plan_budget(plan)
        ok = {"project": "TEST", "budget": {"max_tasks": 3, "max_rounds": 2, "max_concurrency": 2},
              "tasks": plan["tasks"]}
        limits = taskctl.plan_budget(ok)
        self.assertEqual(limits["max_concurrency"], 2)
        self.assertEqual(limits["max_rounds"], 2)

    def test_28_board_shows_next_action(self):
        """看板必须说清楚下一步做什么，而不是只报状态。"""
        import contextlib
        import io

        self.create("GULI-TEST-040")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = self.run_cli("board", "--project", "TEST")
        out = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("GULI-TEST-040", out)
        self.assertIn("assign", out)
        self.assertIn("状态分布", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
