import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import pilot


class Flow(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(self.temp.cleanup)
        self.db = pilot.connect(Path(self.temp.name) / "pilot.db")
        self.addCleanup(self.db.close)
        self.ids = pilot.DemoIdentityProvider()
        self.req = b"synthetic requirements"
        self.proto = b"<html>synthetic prototype</html>"
        self.acc = b'{"case_1":"pass"}'
        self.r = pilot.make_release(self.db, "FOLLOWUP", "writer", "initial", self.req, self.proto, self.acc)

    def decide(self, role, actor, decision="approved", r=None):
        r = r or self.r
        return pilot.decide(self.db, self.ids, r["scope"], r["version"], r["digest"], actor,
                            role, decision, "synthetic review")

    def approve(self):
        self.decide("customer", "customer_a")
        self.decide("owner", "owner_b")

    def evidence(self, r=None, attempt="A01", checks=None):
        r = r or self.r
        return json.dumps({"scope": r["scope"], "version": r["version"],
                           "release_digest": r["digest"], "attempt": attempt,
                           "checks": checks if checks is not None else {"case_1": "pass"}}).encode()

    def test_full_flow_and_once_only(self):
        with self.assertRaises(pilot.PilotError):
            pilot.claim(self.db, self.ids, "FOLLOWUP", 1, self.r["digest"], "A01", "executor")
        with self.assertRaises(pilot.PilotError):
            self.decide("owner", "owner_b")
        self.approve()
        pilot.claim(self.db, self.ids, "FOLLOWUP", 1, self.r["digest"], "A01", "executor")
        with self.assertRaises(pilot.PilotError):
            pilot.claim(self.db, self.ids, "FOLLOWUP", 1, self.r["digest"], "A01", "executor2")
        pilot.submit(self.db, self.ids, "FOLLOWUP", "A01", "executor", self.evidence())
        with self.assertRaises(pilot.PilotError):
            pilot.verify(self.db, self.ids, "FOLLOWUP", "A01", "executor")
        pilot.verify(self.db, self.ids, "FOLLOWUP", "A01", "reviewer")
        self.assertEqual(pilot.handover(self.db, "FOLLOWUP", "A01")["handover"], "SIMULATED_ONLY")
        with self.assertRaises(pilot.PilotError):
            pilot.handover(self.db, "FOLLOWUP", "A01")

    def test_major_pauses_only_affected_scope_and_old_evidence(self):
        self.approve()
        other = pilot.make_release(self.db, "CONTACTS", "writer", "initial", b"contacts", self.proto, self.acc)
        self.decide("customer", "customer_c", r=other)
        self.decide("owner", "owner_d", r=other)
        pilot.claim(self.db, self.ids, "FOLLOWUP", 1, self.r["digest"], "A01", "executor")
        pilot.submit(self.db, self.ids, "FOLLOWUP", "A01", "executor", self.evidence())
        newer = pilot.make_release(self.db, "FOLLOWUP", "writer", "scope change", b"changed", self.proto, self.acc)
        with self.assertRaises(pilot.PilotError):
            pilot.claim(self.db, self.ids, "FOLLOWUP", 1, self.r["digest"], "A02", "executor")
        with self.assertRaises(pilot.PilotError):
            pilot.verify(self.db, self.ids, "FOLLOWUP", "A01", "reviewer")
        with self.assertRaises(pilot.PilotError):
            pilot.claim(self.db, self.ids, "FOLLOWUP", 2, newer["digest"], "A02", "executor")
        pilot.claim(self.db, self.ids, "CONTACTS", 1, other["digest"], "A01", "executor")
        with self.assertRaises(pilot.PilotError):
            self.decide("customer", "customer_a")

    def test_verified_attempt_cannot_handover_after_change(self):
        self.approve()
        pilot.claim(self.db, self.ids, "FOLLOWUP", 1, self.r["digest"], "A01", "executor")
        pilot.submit(self.db, self.ids, "FOLLOWUP", "A01", "executor", self.evidence())
        pilot.verify(self.db, self.ids, "FOLLOWUP", "A01", "reviewer")
        pilot.make_release(self.db, "FOLLOWUP", "writer", "changed permissions", b"permissions v2",
                           self.proto, self.acc)
        with self.assertRaises(pilot.PilotError):
            pilot.handover(self.db, "FOLLOWUP", "A01")

    def test_second_connection_cannot_claim_same_attempt(self):
        self.approve()
        other = pilot.connect(Path(self.temp.name) / "pilot.db")
        try:
            pilot.claim(self.db, self.ids, "FOLLOWUP", 1, self.r["digest"], "A01", "executor")
            with self.assertRaises(pilot.PilotError):
                pilot.claim(other, self.ids, "FOLLOWUP", 1, self.r["digest"], "A01", "other_executor")
            self.assertEqual(self.db.execute("SELECT COUNT(*) FROM pilot_attempts").fetchone()[0], 1)
        finally:
            other.close()

    def test_evidence_exactness_and_tamper(self):
        self.approve()
        pilot.claim(self.db, self.ids, "FOLLOWUP", 1, self.r["digest"], "A01", "executor")
        pilot.submit(self.db, self.ids, "FOLLOWUP", "A01", "executor", self.evidence(checks={"case_1": "fail"}))
        with self.assertRaises(pilot.PilotError):
            pilot.verify(self.db, self.ids, "FOLLOWUP", "A01", "reviewer")
        pilot.claim(self.db, self.ids, "FOLLOWUP", 1, self.r["digest"], "A02", "executor")
        pilot.submit(self.db, self.ids, "FOLLOWUP", "A02", "executor", self.evidence(attempt="A01"))
        with self.assertRaises(pilot.PilotError):
            pilot.verify(self.db, self.ids, "FOLLOWUP", "A02", "reviewer")
        pilot.claim(self.db, self.ids, "FOLLOWUP", 1, self.r["digest"], "A03", "executor")
        pilot.submit(self.db, self.ids, "FOLLOWUP", "A03", "executor", self.evidence(attempt="A03"))
        self.db.execute("UPDATE pilot_attempts SET evidence=? WHERE scope='FOLLOWUP' AND attempt='A03'", (b"{}",))
        with self.assertRaises(pilot.PilotError):
            pilot.verify(self.db, self.ids, "FOLLOWUP", "A03", "reviewer")
        with self.assertRaises(sqlite3.DatabaseError):
            self.db.execute("UPDATE releases SET requirements=? WHERE scope='FOLLOWUP'", (b"tamper",))

    def test_reject_minor_and_rollback(self):
        self.decide("customer", "customer_a", "rejected")
        with self.assertRaises(pilot.PilotError):
            pilot.claim(self.db, self.ids, "FOLLOWUP", 1, self.r["digest"], "A01", "executor")
        r2 = pilot.make_release(self.db, "FOLLOWUP", "writer", "rework", b"new", self.proto, self.acc)
        self.decide("customer", "customer_a", r=r2)
        self.decide("owner", "owner_b", r=r2)
        pilot.minor_note(self.db, self.ids, "FOLLOWUP", "editor", "administrative_note", "meeting ref 7", "filing")
        self.assertEqual(pilot.current_version(self.db, "FOLLOWUP"), 2)
        pilot.claim(self.db, self.ids, "FOLLOWUP", 2, r2["digest"], "A01", "executor")
        with self.assertRaises(pilot.PilotError):
            pilot.minor_note(self.db, self.ids, "FOLLOWUP", "editor", "permissions", "change", "because")
        old = pilot.release(self.db, "FOLLOWUP", 1)
        r3 = pilot.make_release(self.db, "FOLLOWUP", "writer", "rollback", old["requirements"], old["prototype"], old["acceptance"])
        self.assertEqual(r3["version"], 3)
        with self.assertRaises(pilot.PilotError):
            pilot.claim(self.db, self.ids, "FOLLOWUP", 3, r3["digest"], "A02", "executor")

    def test_identity_injection_and_path_guard(self):
        class Deny:
            def resolve(self, actor, role):
                raise pilot.PilotError("denied")
        with self.assertRaises(pilot.PilotError):
            pilot.decide(self.db, Deny(), "FOLLOWUP", 1, self.r["digest"], "x", "customer", "approved", "reason")
        with self.assertRaises(pilot.PilotError):
            pilot.contained(Path(self.temp.name).parent, Path(self.temp.name))


if __name__ == "__main__":
    unittest.main()

