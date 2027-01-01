import json
from pathlib import Path
import unittest

from sce.controlled_revision import AuditPlan, audit, extract
from sce.engine import digest
from sce.revision import Manuscript, Paragraph, revise

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/controlled_revision.json"


def book(text):
    return Manuscript("demo", "Keep the concise register.",
                      (Paragraph("p", text, ("claim",), ("Lio",) if "Lio" in text else (text.split()[0],)),
                       Paragraph("q", "Lio thanked Mira.")))


class AuditTests(unittest.TestCase):
    def test_scoped_revisions(self):
        for mode, source, cases in json.loads(FIXTURE.read_text()):
            original = book(source)
            plan = AuditPlan(original)
            for label, text, status, form in cases:
                with self.subTest(mode=mode, case=label):
                    candidate, report = revise(original, {
                        "mode": "revision", "allowed_paragraphs": ["p"],
                        "expected_manuscript_sha256": original.sha256,
                        "replacements": [{"id": "p", "expected_old_text_sha256": digest(source),
                                          "text": text, "declared_claim_ids": ["claim"]}]
                    })
                    self.assertTrue(report["declared_claim_inventory_preserved"])
                    expected = audit(original, candidate)
                    self.assertEqual(expected, plan.check(candidate))
                    self.assertEqual(expected["status"], status)
                    self.assertEqual(expected["paragraphs"]["p"]["form_changed"], form)

    def test_independent_rows(self):
        rows, forms = extract("At dusk, Bay must not be notified by Ash.")
        self.assertEqual(rows, (("At dusk", "Ash", "notify", "Bay", "must", True),))
        self.assertEqual(forms, ("passive",))
        self.assertEqual(extract("Ash did not warn Bay.")[0],
                         (("", "Ash", "warn", "Bay", "", True),))

    def test_unknown_never_silently_passes(self):
        for raw in ("Ash warned Bay. Possibly.", "Ash warned Bay", "Ash warned Bay..",
                    "Ash said Bay.", "Ash warned Bay.\nThen it rained."):
            self.assertIsNone(extract(raw))
            self.assertEqual(AuditPlan(book(raw)).check(book(raw))["status"], "unknown")
            self.assertEqual(audit(book(raw), book("Ash warned Bay."))["status"], "unknown")

    def test_boundaries(self):
        src = book("Lio warned Mira.")
        plan = AuditPlan(src)
        for bad in (Manuscript("other", src.voice_contract, src.paragraphs),
                    Manuscript(src.project, "changed", src.paragraphs),
                    Manuscript(src.project, src.voice_contract, src.paragraphs[::-1])):
            with self.assertRaises(ValueError):
                plan.check(bad)

    def test_mixed_and_no_cache_leak(self):
        src = book("Lio warned Mira.")
        plan = AuditPlan(src)
        mixed = Manuscript(src.project, src.voice_contract,
                           (Paragraph("p", "Unparsed."), Paragraph("q", "Mira thanked Lio.")))
        report = plan.check(mixed)
        self.assertEqual(report["status"], "changed")
        self.assertEqual(report["paragraphs"]["p"]["status"], "unknown")
        self.assertEqual(plan.check(src)["status"], "match")

    def test_negatives_and_asymmetric_inputs(self):
        for bad in ("A must was warned by B.", "A was warn by B.", "A did warned B.",
                    "A may notified B.", "A was warned B.", "A warn B.",
                    "A must be warn by B.", "A not warn B.", "A must warn by B."):
            self.assertIsNone(extract(bad), bad)
        before = book("At dusk, Gale did not follow Jet.")
        after = book("At dusk, Jet was not followed by Gale.")
        self.assertEqual(AuditPlan(before).check(after)["status"], "match")
        self.assertEqual(audit(after, book("At dusk, Gale followed Jet."))["status"], "changed")
        with self.assertRaises(ValueError):
            AuditPlan(Manuscript("empty", "plain", ()))
        with self.assertRaises(ValueError):
            AuditPlan(before).check(Manuscript(before.project, before.voice_contract,
                                               before.paragraphs[:1]))

    def test_source_list_mutation_cannot_reuse_stale_parse(self):
        original = book("Ash approved Bay.")
        items = list(original.paragraphs)
        plan = AuditPlan(Manuscript(original.project, original.voice_contract, items))
        items[0] = Paragraph("p", "Bay approved Ash.")
        self.assertEqual(plan.check(book(items[0].text))["status"], "changed")

    def test_transfer_matrix(self):
        # Orthogonal combinations outside the original fixture. Independent
        # templates specify both surface forms and the expected directed edge.
        for verb, past in (("visit", "visited"), ("approve", "approved"),
                           ("reject", "rejected"), ("observe", "observed")):
            for time in ("", "At dusk", "Before noon", "After noon"):
                prefix = time + ", " if time else ""
                for modal in ("", "must", "may"):
                    for neg in (False, True):
                        aux = (modal + " ") if modal else ""
                        no = "not " if neg else ""
                        action = (aux or ("did " if neg else "")) + no
                        action += verb if modal or neg else past
                        passive = (aux + no + "be " if modal else "was " + no) + past
                        src = prefix + "Delta " + action + " Echo."
                        dst = prefix + "Echo " + passive + " by Delta."
                        want = ((time, "Delta", verb, "Echo", modal, neg),)
                        self.assertEqual(extract(src), (want, ("active",)))
                        self.assertEqual(extract(dst), (want, ("passive",)))
