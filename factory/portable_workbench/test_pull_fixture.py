from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import unittest
from pull_fixture import Pull, pilot
from server_portable import Portable, ROOT

class PullTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=ROOT); self.addCleanup(tmp.cleanup)
        self.app=Portable(Path(tmp.name),"http://127.0.0.1:1/mcp")
        self.app.handle("release",{})
        self.tid="GULI-SYNTH-084"
        self.app.handle("task",{"task_id":self.tid})
        self.now=10000
        self.key="isolated-fixture-only-not-live"
        self.q=Pull(self.app.dbpath,self.key,clock=lambda:self.now)
    def approve(self):
        self.app.handle("confirm",{}); self.app.handle("approve",{})
    def test_dual_approval_before_queue(self):
        with self.assertRaises(pilot.PilotError): self.q.enqueue(self.tid)
        self.app.handle("confirm",{})
        with self.assertRaises(pilot.PilotError): self.q.enqueue(self.tid)
        self.app.handle("approve",{})
        self.assertEqual(self.q.enqueue(self.tid),"queued")
    def test_scoped_key_and_single_claim(self):
        self.approve(); self.q.enqueue(self.tid)
        with self.assertRaises(PermissionError): self.q.claim("bad credential")
        with ThreadPoolExecutor(2) as pool:
            found=list(pool.map(lambda _: self.q.claim(self.key),range(2)))
        self.assertEqual(sum(x is not None for x in found),1)
        self.assertEqual(self.q.enqueue(self.tid),"claimed")
    def test_major_change_before_claim_or_receipt(self):
        self.approve(); self.q.enqueue(self.tid); env=self.q.claim(self.key)
        self.app.handle("major-change",{"requirements":"new synthetic draft"})
        with self.assertRaises(pilot.PilotError): self.q.receipt(self.key,env,"f"*64)
        self.assertIsNone(self.q.claim(self.key))
    def test_queued_job_with_superseded_digest_never_claims(self):
        self.approve(); self.q.enqueue(self.tid)
        self.app.handle("major-change",{"requirements":"superseding synthetic draft"})
        self.assertIsNone(self.q.claim(self.key))
    def test_wrong_receipt_and_replay(self):
        self.approve(); self.q.enqueue(self.tid); env=self.q.claim(self.key)
        with self.assertRaises(ValueError): self.q.receipt(self.key,{**env,"engine":"native-mcp"},"f"*64)
        with self.assertRaises(PermissionError): self.q.receipt(self.key,{**env,"lease":"wrong"},"f"*64)
        self.assertEqual(self.q.receipt(self.key,env,"f"*64),"received_unreviewed")
        self.assertEqual(self.q.receipt(self.key,env,"f"*64),"replay")
        with self.assertRaises(ValueError): self.q.receipt(self.key,env,"a"*64)
        self.assertFalse(self.app.handle("status",{})["accepted"])
    def test_disconnect_never_requeues(self):
        self.approve(); self.q.enqueue(self.tid); env=self.q.claim(self.key)
        self.now+=121
        self.assertIsNone(self.q.claim(self.key))
        self.assertEqual(self.q.enqueue(self.tid),"needs_reconcile")
        with self.assertRaises(ValueError): self.q.receipt(self.key,env,"f"*64)

if __name__=="__main__":unittest.main()

