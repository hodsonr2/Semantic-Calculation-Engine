import copy
import unittest
from sce.engine import digest
from sce.revision import Manuscript, Paragraph, revise, render

class RevisionTests(unittest.TestCase):
    def setUp(self):
        # Synthetic passage, not an excerpt from Robert's manuscript.
        self.m=Manuscript("synthetic_nonfiction","Persuasive continuous prose; preserve qualifications.",
          (Paragraph("p1","A machine need not be an incomplete animal. That possibility requires examination.",
                     ("claim1","qualification"),("need not",)),
           Paragraph("p2","A difference in organization is not proof of a difference in purpose. These claims must be tested separately.",
                     ("claim2",),("not proof",))))
        self.tx={"mode":"revision","expected_manuscript_sha256":self.m.sha256,"allowed_paragraphs":["p1"],
                 "replacements":[{"id":"p1","expected_old_text_sha256":digest(self.m.paragraphs[0].text),
                  "text":"A machine need not be an incomplete animal. We must examine that possibility without assuming the result.",
                  "declared_claim_ids":["claim1","qualification"]}]}
    def test_scope_and_voice_contract(self):
        updated,report=revise(self.m,self.tx)
        self.assertIs(updated.paragraphs[1],self.m.paragraphs[1])
        self.assertEqual(updated.voice_contract,self.m.voice_contract)
        self.assertEqual(report["unchanged_paragraphs"],["p2"])
        self.assertTrue(render(updated).endswith(self.m.paragraphs[1].text))
        self.assertIn("not adjudicated",report["status"])
    def test_drift_and_mode_switch_blocked(self):
        for field,value in [("mode","book"),("expected_manuscript_sha256","bad"),("allowed_paragraphs",["p2"])]:
            bad=copy.deepcopy(self.tx); bad[field]=value
            with self.assertRaises(ValueError): revise(self.m,bad)
        for field,value in [("text","AI is an incomplete animal."),("declared_claim_ids",["claim1"]),("expected_old_text_sha256","bad")]:
            bad=copy.deepcopy(self.tx); bad["replacements"][0][field]=value
            with self.assertRaises(ValueError): revise(self.m,bad)
    def test_limits_same_phrase_different_meaning_passes(self):
        bad=copy.deepcopy(self.tx)
        bad["replacements"][0]["text"]="A machine need not be an incomplete animal, which proves every machine has a purpose. No examination is necessary."
        _,r=revise(self.m,bad)
        self.assertIn("not adjudicated",r["status"]) # structural check correctly makes no guarantee
