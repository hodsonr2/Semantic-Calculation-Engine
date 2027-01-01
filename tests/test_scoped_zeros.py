import itertools
import random
import unittest
from sce.engine import evaluate, intervene
from sce.zeros_factorized import search_factorized_zeros
from test_zeros_factorized import model, request


def without_rule_count(result):
    return {**result, "counts": {k:v for k,v in result["counts"].items()
                                 if k != "local_rule_evaluations"}}


class ScopedZerosTests(unittest.TestCase):
    def assert_parity(self, state, req, **kwargs):
        actual = search_factorized_zeros(state, req, **kwargs)
        reference = search_factorized_zeros(state, req, evaluation="full", **kwargs)
        self.assertEqual(without_rule_count(actual), without_rule_count(reference))
        self.assertLessEqual(actual["counts"]["local_rule_evaluations"],
                             reference["counts"]["local_rule_evaluations"])
        return actual, reference

    def test_demanded_ancestors_current_state_and_mixed_unknown(self):
        s = model(dict(x=False, y=False, u=None, gate=False), [
            ("rx", "or", ("x","u")), ("nx", "not", ("x",)),
            ("px", "copy", ("nx",)), ("ry", "copy", ("y",)),
            ("joint", "and", ("rx","ry")), ("fixed", "not", ("u",))])
        # Current snapshot, not original Fact.value, is the reference.
        s, _ = intervene(s, {"id":"prior", "expected_state_sha256":s.sha256,
                             "changes":[{"id":"x","old":False,"new":True}]})
        q = request(s, {"x":[False,True,None],"y":[False,True,None]},
                    {"rx":True,"ry":False}, objective="all",
                    project=["px","fixed"], max_solutions=1)
        # Independent 9-world oracle: one verified (T,F), five unresolved,
        # three violated by y=T; x OR UNKNOWN masks only x=T.
        actual, reference = self.assert_parity(s,q)
        self.assertEqual((actual["verified_count"],actual["unresolved_count"]),(1,5))
        self.assertEqual(actual["solutions"][0]["assignment"],{"x":True,"y":False})
        self.assertIsNone(actual["solutions"][0]["transaction"])
        self.assertEqual(actual["solutions"][0]["candidate_sha256"],s.sha256)
        self.assertEqual(actual["projection"]["px"]["observed_options"],[False])
        self.assertEqual(actual["projection"]["fixed"]["observed_options"],[None])
        self.assertEqual(actual["counts"]["local_rule_evaluations"],12)
        self.assertEqual(reference["counts"]["local_rule_evaluations"],36)
        self.assertEqual(actual["components"],[["x"],["y"]])
        gate = {**q,"constraints":q["constraints"]+[{"id":"gate","value":True}]}
        a,_ = self.assert_parity(s,gate)
        self.assertEqual((a["verified_count"],a["unresolved_count"]),(0,0))
        self.assertEqual(a["factors"],actual["factors"]) # diagnostics retained
        for mode in ("scoped","full"):
            with self.assertRaises(ValueError):
                search_factorized_zeros(s,{**q,"project":["joint"]},evaluation=mode)
        self.assert_parity(s,q,max_states_per_component=2)
        with self.assertRaises(ValueError):
            search_factorized_zeros(s,q,evaluation="approximate")

    def test_unused_cross_factor_rules_and_empty_plan(self):
        s = model(dict(x=False,y=True,gate=True), [
            ("nx","not",("x",)),("joint","and",("nx","y"))])
        q = request(s,{"x":[False,True],"y":[False,True]},
                    {"gate":True},weights={"x":0,"y":0},max_solutions=4)
        a,b = self.assert_parity(s,q)
        self.assertEqual(a["selected_count"],4)
        self.assertEqual(a["counts"]["local_rule_evaluations"],0)
        self.assertEqual(b["counts"]["local_rule_evaluations"],8)
        self.assertEqual(len(a["solutions"]),4)
        # Materialized examples still compute all nodes and transaction hashes.
        for row in a["solutions"]:
            candidate = intervene(s,row["transaction"])[0] if row["transaction"] else s
            self.assertEqual(candidate.sha256,row["candidate_sha256"])
        self.assert_parity(s,request(s,{},{"gate":True},project=["joint"]))

    def test_random_deep_dag_full_reference(self):
        rng = random.Random(20270102)
        V=[False,True,None]
        for n in range(100):
            facts={i:rng.choice(V) for i in "abcdu"}
            rules=[("fixed","not",("u",)),
                   ("a1","or",("a","fixed")),("a2","not",("a1",)),
                   ("b1","and",("b","a2")),("p","or",("a1","b1")),
                   ("c1","copy",("c",)),("d1","not",("d",)),
                   ("d2","or",("d1","c1")),("q","and",("d2","fixed")),
                   ("irrelevant","or",("p","q"))]
            s=model(facts,rules)
            domains={i:rng.choice([[False],[True],[None],V]) for i in "abcd"}
            constraints={"b1":rng.choice([False,True]),"d2":rng.choice([False,True])}
            if n%3==0: constraints["fixed"]=rng.choice([True,False])
            extra={"weights":{i:rng.randrange(4) for i in domains},
                   "max_solutions":rng.randrange(1,5),"project":["p","q","fixed","a","d"]}
            if n%2:extra["interactions"]=[{"ids":["b","c"],"coefficient":rng.randrange(-5,6)}]
            for objective in ("all","minimum_cost"):
                self.assert_parity(s,request(s,domains,constraints,objective=objective,**extra))


if __name__ == "__main__":
    unittest.main()
