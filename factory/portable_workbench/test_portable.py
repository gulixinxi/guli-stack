import os, tempfile, unittest
from pathlib import Path
from server_portable import Portable, ROOT

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(self.tmp.cleanup)
        self.app=Portable(Path(self.tmp.name),"http://127.0.0.1:1/mcp",os.environ.get("GULI_VERIFY_REAL_CODEX")=="1")
        self.app.handle("release",{})
        self.task={"task_id":"GULI-SYNTH-083"}
        self.assertEqual(self.app.handle("task",self.task)["engine"],"codex")
    def test_provider_cannot_switch(self):
        with self.assertRaisesRegex(ValueError,"provider is fixed"):
            self.app.handle("dispatch",{**self.task,"engine":"native-mcp"})
        self.assertEqual(self.app.handle("status",{})["engines"][self.task["task_id"]],"codex")
        self.assertEqual(self.app.handle("status",{})["claims"],[])
    def test_real_run_is_opt_in(self):
        self.app.enable_codex=False
        with self.assertRaisesRegex(ValueError,"explicitly enabled"):
            self.app.handle("dispatch",self.task)
    @unittest.skipUnless(os.environ.get("GULI_VERIFY_REAL_CODEX")=="1","explicit real Codex echo test only")
    def test_real_softroute_receipt_and_review(self):
        self.assertNotEqual(self.app.handle("dispatch",self.task)["exit_code"],0)
        self.assertEqual(self.app.handle("status",{})["claims"],[])
        self.app.handle("confirm",{});self.app.handle("approve",{})
        got=self.app.handle("dispatch",self.task)
        self.assertEqual(got["exit_code"],0,got)
        self.assertNotEqual(self.app.handle("dispatch",self.task)["exit_code"],0)
        with self.assertRaisesRegex(ValueError,"independent"):
            self.app.handle("accept",{**self.task,"reviewer":"codex-test"})
        got=self.app.handle("accept",self.task)
        self.assertTrue(got["accepted"],got)
        self.assertTrue(self.app.handle("accept",self.task)["replay"])
        self.assertEqual(len(self.app.handle("status",{})["claims"]),1)
        self.app.handle("major-change",{"requirements":"synthetic changed"})
        with self.assertRaises(Exception):
            self.app.handle("accept",self.task)

if __name__=="__main__":unittest.main()
