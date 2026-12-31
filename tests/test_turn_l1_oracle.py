"""Independent finite-world oracle for TURN-L1's frozen D/L relations."""

from itertools import product
import unittest

from sce.turn_l1 import EvidenceEvent, TurnL1Evaluator


def binary_completions(value):
    """UNKNOWN represents either binary value in a possible completion."""
    return (0, 1) if value is None else (value,)


def consensus(values):
    observed = set(values)
    return next(iter(observed)) if len(observed) == 1 else None


class TestTurnL1Oracle(unittest.TestCase):
    def test_all_27_value_and_structural_lineage_combinations(self):
        evaluator = TurnL1Evaluator()
        for a, b, e in product((0, 1, None), repeat=3):
            with self.subTest(A=a, B=b, E=e):
                worlds = tuple(product(*map(binary_completions, (a, b, e))))
                # Evaluate Boolean possible worlds independently, not using
                # the implementation's Strong Kleene operators.
                expected_d = consensus(x & y for x, y, _ in worlds)
                expected_l = consensus(x & (y | z) for x, y, z in worlds)
                events = [
                    EvidenceEvent("source-A", "A", "AUTH", a, timestamp=1),
                    EvidenceEvent("source-B", "B", "AUTH", b, timestamp=2),
                    EvidenceEvent("source-E", "E", "AUTH", e, timestamp=3),
                ]
                actual = evaluator.evaluate(events)
                self.assertEqual(actual["D"].value, expected_d)
                self.assertEqual(actual["L"].value, expected_l)
                self.assertEqual(actual["D"].lineage, frozenset(("source-A", "source-B")))
                self.assertEqual(
                    actual["L"].lineage, frozenset(("source-A", "source-B", "source-E"))
                )
                self.assertIsNone(actual["R-new"].value)
                self.assertEqual(actual["R-new"].lineage, frozenset())
                self.assertEqual(actual["R-old"], "GRANTED{J0}")


if __name__ == "__main__":
    unittest.main()
