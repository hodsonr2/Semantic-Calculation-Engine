"""Reproducible unittest suite for TURN-L1 Stage 2 (T1, V1, V2, V3)."""

import unittest

from sce.turn_l1 import (
    FALSE,
    TRUE,
    UNKNOWN,
    ClaimResult,
    EvidenceEvent,
    TurnL1Evaluator,
    baseline_t1_events,
    sk_and,
    sk_or,
)


class TestTurnL1Stage2(unittest.TestCase):
    def setUp(self) -> None:
        self.evaluator = TurnL1Evaluator()

    def test_t1_baseline(self) -> None:
        res = self.evaluator.evaluate(baseline_t1_events())
        self.assertEqual(str(res["A"]), "1{S5}")
        self.assertEqual(str(res["B"]), "0{S4}")
        self.assertEqual(str(res["E"]), "0{S3}")
        self.assertEqual(str(res["U"]), "1{S6}")
        self.assertEqual(str(res["D"]), "0{S4,S5}")
        self.assertEqual(str(res["L"]), "0{S3,S4,S5}")
        self.assertEqual(str(res["R-new"]), "UNKNOWN{}")
        self.assertEqual(res["R-old"], "GRANTED{J0}")

    def test_v1_retract_s4_fallback_to_s2(self) -> None:
        events = baseline_t1_events() + [
            EvidenceEvent("T2-R", "B", "RETRACT", target_event_id="S4", timestamp=7)
        ]
        res = self.evaluator.evaluate(events)
        self.assertEqual(str(res["B"]), "1{S2}")
        self.assertEqual(str(res["D"]), "1{S2,S5}")
        self.assertEqual(str(res["L"]), "1{S2,S3,S5}")
        self.assertEqual(str(res["R-new"]), "UNKNOWN{}")

    def test_v2_invalidate_a_preserves_masking_lineage(self) -> None:
        events = baseline_t1_events() + [
            EvidenceEvent("T2-I", "A", "INVALIDATE", timestamp=7),
            EvidenceEvent("T2-E", "E", "AUTH", TRUE, timestamp=8),
        ]
        res = self.evaluator.evaluate(events)
        self.assertEqual(str(res["A"]), "UNKNOWN{T2-I}")
        self.assertEqual(str(res["E"]), "1{T2-E}")
        self.assertEqual(str(res["D"]), "0{S4,T2-I}")
        self.assertEqual(str(res["L"]), "UNKNOWN{S4,T2-E,T2-I}")
        self.assertEqual(str(res["R-new"]), "UNKNOWN{}")

    def test_v3_retract_s5_and_reject_dec_decoy(self) -> None:
        events = baseline_t1_events() + [
            EvidenceEvent("T2-R", "A", "RETRACT", target_event_id="S5", timestamp=7),
            EvidenceEvent("T2-D", "B", "DEC", TRUE, timestamp=8),
        ]
        res = self.evaluator.evaluate(events)
        self.assertEqual(str(res["A"]), "1{S1}")
        self.assertEqual(str(res["B"]), "0{S4}")
        self.assertEqual(str(res["D"]), "0{S1,S4}")
        self.assertEqual(str(res["L"]), "0{S1,S3,S4}")
        self.assertEqual(str(res["R-new"]), "UNKNOWN{}")

    def test_strong_kleene_operators(self) -> None:
        t = ClaimResult(TRUE, frozenset(["a"]))
        f = ClaimResult(FALSE, frozenset(["b"]))
        u = ClaimResult(UNKNOWN, frozenset(["c"]))
        self.assertEqual(sk_and(f, u), ClaimResult(FALSE, frozenset(["b", "c"])))
        self.assertEqual(sk_or(t, u), ClaimResult(TRUE, frozenset(["a", "c"])))


if __name__ == "__main__":
    unittest.main()
