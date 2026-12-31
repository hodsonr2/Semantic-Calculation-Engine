"""Synthetic adapter test. No private manuscript material is required."""
import json
import tempfile
import unittest
from pathlib import Path
from sce.engine import canonical, digest
from sce.legacy import import_way_of_father, factorize, expand

def synthetic_checkpoint(folder: Path):
    parent="C001.p01"; atom_id=parent+".a01"
    span="The gate closes when the bell rings."
    rel=[atom_id,span,"condition","bell rings","implies","gate closes","conditional"]
    prov="synthetic-proposed"
    atom={"tuple":rel,"provenance":prov}
    chapters={"1":{"source_text":span,"parts":[span],"parts_sha256":digest([span])}}
    manifest=digest(chapters)
    state={"source_manifest_sha256":manifest,"chapters":{"1":{parent:{"atoms":{atom_id:atom}}}}}
    flat={"chapters":{"1":{"rows":[[parent,*rel,prov]]}}}
    graph={"chapters":{"1":{"nodes":{"n1":"bell rings","n2":"gate closes"},
                           "edges":[[parent,atom_id,span,"condition","n1","implies","n2","conditional",prov]]}}}
    sources={"chapters":chapters,"chapter_manifest_sha256":manifest}
    for name, data in [("state_current.json",state),("flat_partial.json",flat),
                       ("graph_partial.json",graph),("Round2_Locked_Source_Witness.json",sources)]:
        (folder/name).write_text(json.dumps(data),encoding="utf-8")

class LegacyTests(unittest.TestCase):
    def test_synthetic_lossless_adapter(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)
            synthetic_checkpoint(path)
            rows=import_way_of_father(path)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["source_span"],"The gate closes when the bell rings.")
            self.assertEqual(rows[0]["review_status"],"proposed")
            self.assertEqual(rows[0]["status"],"interpretation")
            self.assertEqual(canonical(expand(factorize(rows))),canonical(rows))

    def test_reject_changed_source_and_graph(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)
            synthetic_checkpoint(path)
            src=path/"Round2_Locked_Source_Witness.json"
            data=json.loads(src.read_text())
            data["chapters"]["1"]["source_text"]="The gate stays open."
            src.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,"source lock drift"): import_way_of_father(path)
            synthetic_checkpoint(path)
            graph=path/"graph_partial.json"
            data=json.loads(graph.read_text())
            data["chapters"]["1"]["nodes"]["n2"]="gate opens"
            graph.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,"graph/flat mismatch"): import_way_of_father(path)

    def test_reject_invalid_dictionary_reference(self):
        malformed={"labels":["x"],"rows":[{"left":-1,"right":0}]}
        with self.assertRaisesRegex(ValueError,"invalid label reference"): expand(malformed)
