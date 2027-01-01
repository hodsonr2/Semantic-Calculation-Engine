import copy
import itertools
import unittest
from sce.synthesis import Relation, World, synthesize, verify_plan, render_contrasts, compile_request
from sce.engine import digest

def fixture(a=True, ta=True, b=False, tb=True):
    # Synthetic: two protocols broadcast to all. One logs for fairness, one
    # broadcasts regardless of fairness. A shared mechanism needn't determine motive.
    source=World("protocol_A",(
        Relation("a","uniform_delivery",("router_A","clients_A"),a,"synthetic source A"),
        Relation("b","fairness_motive",("router_A",),b,"synthetic source B"),
        Relation("c","nondepleting",("buffer_A",),True,"synthetic source C"),
        Relation("d","retire_marker",("marker_A",),True,"synthetic source D")))
    target=World("protocol_B",(
        Relation("ta","uniform_delivery",("router_B","clients_B"),ta,"synthetic target A"),
        Relation("tb","fairness_motive",("router_B",),tb,"synthetic target B")))
    contract=dict(roles={"router_A":"router_B","clients_A":"clients_B","buffer_A":"buffer_B"},
                  contrasts=[("a","b")],analogies=["c"],
                  displacements={"d":"target has no marker"})
    return source,target,contract

class SynthesisTests(unittest.TestCase):
    def test_every_ternary_assignment_against_independent_oracle(self):
        # Independent truth-table oracle: find explicit counterexamples to each
        # implication from the two finite witnesses, not an equality test on IDs.
        count=0
        for a,ta,b,tb in itertools.product([False,True,None],repeat=4):
            s,t,k=fixture(a,ta,b,tb)
            result=synthesize(s,t,**k)
            false_examples=[i for i,(x,y) in enumerate([(a,b),(ta,tb)]) if x is True and y is False]
            true_examples=[i for i,(x,y) in enumerate([(a,b),(ta,tb)]) if x is True and y is True]
            expected=bool(false_examples and true_examples)
            self.assertEqual(bool(result["derived"]),expected,(a,ta,b,tb))
            if expected:
                count+=1
                d=result["derived"][0]
                self.assertIn(d["refutes_condition_implies_property"]["world"],[s.id,t.id])
                self.assertIs(d["refutes_condition_implies_property"]["property_value"],False)
                self.assertIs(d["refutes_condition_implies_not_property"]["property_value"],True)
                self.assertNotEqual(d["refutes_condition_implies_property"]["world"],d["refutes_condition_implies_not_property"]["world"])
            self.assertEqual([o["source"]["id"] for o in result["outcomes"]],["a","b","c","d"])
        self.assertEqual(count,2)

    def test_order_status_provenance_and_nonmutation(self):
        s,t,k=fixture(); initial=(digest(s.record()),digest(t.record()))
        p=synthesize(s,t,**k)
        self.assertEqual([r["outcome"] for r in p["outcomes"]],
                         ["retained","witnessed_contrast","analogical_proposal","declared_displacement"])
        self.assertEqual(p["status"],"candidate_requires_review")
        self.assertEqual(p["outcomes"][2]["proposal"]["status"],"hypothesis")
        self.assertIsNone(p["outcomes"][2]["proposal"]["target_truth"])
        self.assertEqual(p["outcomes"][1]["source"]["value"],False)
        self.assertEqual(p["outcomes"][1]["target"]["value"],True)
        self.assertEqual(initial,(digest(s.record()),digest(t.record())))
        self.assertEqual(len(render_contrasts(p)),1)
        self.assertTrue(verify_plan(p,s,t,**k))

    def test_json_request(self):
        import json
        s,t,k=fixture()
        data=json.loads(json.dumps({"schema":1,"source":s.record(),"target":t.record(),"contract":k}))
        plan=compile_request(data)
        self.assertEqual(plan,synthesize(s,t,**k))
        self.assertEqual(plan["schema"],2)
        old=copy.deepcopy(plan); old["schema"]=1
        with self.assertRaises(ValueError): verify_plan(old,s,t,**k)

    def test_no_silent_equivalence(self):
        s,t,k=fixture()
        k["contrasts"]=[]
        p=synthesize(s,t,**k)
        self.assertEqual(p["outcomes"][1]["outcome"],"unresolved_conflict")
        self.assertIn("b",p["unresolved"])
        self.assertEqual(p["derived"],[])

    def test_analogy_does_not_overwrite_contradiction(self):
        s,t,k=fixture()
        t=World(t.id,t.relations+(Relation("tc","nondepleting",("buffer_B",),False,"test"),))
        p=synthesize(s,t,**k)
        self.assertEqual(p["outcomes"][2]["outcome"],"unresolved_conflict")
        self.assertNotIn("proposal",p["outcomes"][2])

    def test_target_only_not_erased(self):
        s,t,k=fixture()
        t=World(t.id,t.relations+(Relation("extra","require_audit",("router_B",),True,"test"),))
        p=synthesize(s,t,**k)
        self.assertEqual([r["id"] for r in p["target_only"]],["extra"])

    def test_unmapped_and_unknown_not_guessed(self):
        s,t,k=fixture()
        del k["roles"]["buffer_A"]
        p=synthesize(s,t,**k)
        self.assertEqual(p["outcomes"][2]["outcome"],"unmapped")
        s,t,k=fixture(b=None)
        p=synthesize(s,t,**k)
        self.assertEqual(p["outcomes"][1]["outcome"],"failed_contrast")
        self.assertEqual(p["outcomes"][1]["semantic_relation"],"source_unknown")
        k["contrasts"]=[]
        self.assertEqual(synthesize(s,t,**k)["outcomes"][1]["outcome"],"source_unknown")
        self.assertEqual(p["derived"],[])

    def test_reject_alias_collision_and_conflicting_instructions(self):
        s,t,k=fixture()
        k["roles"]["clients_A"]="router_B"
        with self.assertRaises(ValueError): synthesize(s,t,**k)
        s,t,k=fixture(); k["analogies"].append("b")
        with self.assertRaises(ValueError): synthesize(s,t,**k)
        s,t,k=fixture(); k["displacements"]["a"]="hide anchor"
        with self.assertRaises(ValueError): synthesize(s,t,**k)
        s,t,k=fixture(); k["displacements"]["d"]=""
        with self.assertRaises(ValueError): synthesize(s,t,**k)

    def test_disconnected_contrast_and_displacement_cannot_hide_conflict(self):
        s,t,k=fixture()
        k["contrasts"]=[("a","c")]; k["analogies"]=[]
        with self.assertRaises(ValueError): synthesize(s,t,**k)
        s,t,k=fixture()
        k["contrasts"]=[]; k["displacements"]["b"]="avoid the conflict"
        p=synthesize(s,t,**k)
        self.assertEqual(p["outcomes"][1]["outcome"],"unresolved_conflict")

    def test_tampered_plan_negative_controls(self):
        s,t,k=fixture(); p=synthesize(s,t,**k)
        for mutation in ("erase_conflict","invert_proposal","delete_obligation","promote_hypothesis",
                         "fake_witness","reorder","invent_target","erase_unresolved"):
            q=copy.deepcopy(p)
            if mutation=="erase_conflict": q["derived"]=[]
            elif mutation=="invert_proposal": q["outcomes"][2]["proposal"]["value"]=False
            elif mutation=="delete_obligation": del q["outcomes"][3]
            elif mutation=="promote_hypothesis": q["outcomes"][2]["proposal"]["status"]="established"
            elif mutation=="fake_witness": q["derived"][0]["witnesses"][0]["witness"]="unverified"
            elif mutation=="reorder": q["outcomes"].reverse()
            elif mutation=="invent_target": q["outcomes"][2]["proposal"]["target_truth"]=True
            else: q["unresolved"]=["fake"]
            with self.subTest(mutation=mutation):
                with self.assertRaises(ValueError): verify_plan(q,s,t,**k)

    def test_reject_stale_input_or_unapproved_displacement(self):
        s,t,k=fixture(); plan=synthesize(s,t,**k)
        s2,t2,k2=fixture(tb=False)
        with self.assertRaises(ValueError): verify_plan(plan,s2,t2,**k2)
        k["displacements"]={}
        with self.assertRaises(ValueError): verify_plan(plan,s,t,**k)

    def test_reject_padded_identifiers_and_scalar_operands(self):
        for bad in (" router_A", "router_A ", "\t", ""):
            with self.subTest(bad=bad):
                for fields in ((bad,"predicate",("operand",)), ("id",bad,("operand",)),
                               ("id","predicate",(bad,))):
                    with self.assertRaises(ValueError): Relation(*fields, True, "witness")
                with self.assertRaises(ValueError): World(bad,fixture()[0].relations)
                s,t,k=fixture(); k["roles"]["router_A"]=bad
                with self.assertRaises(ValueError): synthesize(s,t,**k)
        with self.assertRaises(ValueError): Relation("id","predicate","AB",True,"witness")

    def test_displacement_with_known_agreement_is_flagged(self):
        s,t,k=fixture(tb=False)
        k["contrasts"]=[]; k["displacements"]["b"]="editorial displacement"
        row=synthesize(s,t,**k)["outcomes"][1]
        self.assertEqual(row["outcome"],"declared_displacement")
        self.assertIs(row["displacement_agrees_with_target"],True)
        s,t,k=fixture(); k["contrasts"]=[]; k["displacements"]["b"]="editorial displacement"
        row=synthesize(s,t,**k)["outcomes"][1]
        self.assertEqual(row["outcome"],"unresolved_conflict")
        self.assertIs(row["displacement_agrees_with_target"],False)

    def test_partial_contrast_has_per_request_outcomes(self):
        s,t,k=fixture()
        s=World(s.id,s.relations+(Relation("e","second_condition",("router_A",),True,"source"),))
        t=World(t.id,t.relations+(Relation("te","second_condition",("router_B",),False,"target"),))
        k["contrasts"]=[("a","b"),("e","b")]
        plan=synthesize(s,t,**k)
        row=plan["outcomes"][1]
        self.assertEqual(row["outcome"],"partially_witnessed_contrast")
        self.assertEqual(row["contrast_requests"],[
            {"condition_id":"a","status":"witnessed"},{"condition_id":"e","status":"failed"}])
        self.assertEqual(plan["failed_contrast_requests"],[["e","b"]])
        self.assertIn("b",plan["unresolved"])
        self.assertIn("b",plan["review_required"])
        self.assertEqual(plan["status"],"unresolved")
        self.assertTrue(verify_plan(plan,s,t,**k))
        tampered=copy.deepcopy(plan)
        tampered["outcomes"][1]["contrast_requests"][1]["status"]="witnessed"
        with self.assertRaises(ValueError): verify_plan(tampered,s,t,**k)
        tampered=copy.deepcopy(plan)
        tampered["outcomes"][1]["outcome"]="witnessed_contrast"
        with self.assertRaises(ValueError): verify_plan(tampered,s,t,**k)

    def test_multi_request_aggregate_exhaustive(self):
        # Independent oracle for two conditions sharing one property.
        counts=[0,0,0]
        for a,ta,e,te,b,tb in itertools.product([False,True,None],repeat=6):
            s,t,k=fixture(a,ta,b,tb)
            s=World(s.id,s.relations+(Relation("e","second_condition",("router_A",),e,"source"),))
            t=World(t.id,t.relations+(Relation("te","second_condition",("router_B",),te,"target"),))
            k["contrasts"]=[("a","b"),("e","b")]
            plan=synthesize(s,t,**k)
            row=plan["outcomes"][1]
            opposite=b is not None and tb is not None and b is not tb
            expected=[a is True and ta is True and opposite,
                      e is True and te is True and opposite]
            self.assertEqual([v["status"]=="witnessed" for v in row["contrast_requests"]],expected)
            n=sum(expected);counts[n]+=1
            self.assertEqual("b" in plan["unresolved"],not all(expected))
            self.assertEqual(len(plan["derived"]),n)
            expected_relation=("source_unknown" if b is None else "target_unknown" if tb is None
                               else "retained" if b is tb else "opposed")
            self.assertEqual(row["semantic_relation"],expected_relation)
            if n:
                self.assertEqual(row["outcome"],"witnessed_contrast" if n==2 else "partially_witnessed_contrast")
                self.assertIn("b",plan["review_required"])
            else:
                self.assertEqual(row["outcome"],"failed_contrast")
                self.assertIn("b",plan["review_required"])
            self.assertTrue(verify_plan(plan,s,t,**k))
        self.assertEqual(counts,[695,32,2])

    def test_failed_contrast_remains_loud_across_relation_states(self):
        # Frozen one-request control: failure cannot masquerade as retention,
        # missing mapping, UNKNOWN, or an ordinary unresolved opposition.
        for b,tb,expected in [(False,False,"retained"),(None,True,"source_unknown"),
                              (True,None,"target_unknown"),(True,False,"opposed")]:
            s,t,k=fixture(a=False,b=b,tb=tb)
            plan=synthesize(s,t,**k); row=plan["outcomes"][1]
            self.assertEqual(plan["schema"],2)
            self.assertEqual((row["outcome"],row["semantic_relation"]),("failed_contrast",expected))
            self.assertEqual(row["contrast_requests"],[{"condition_id":"a","status":"failed"}])
            self.assertIn("b",plan["unresolved"]); self.assertIn("b",plan["review_required"])
            self.assertEqual(plan["status"],"unresolved")
            self.assertEqual(row["source"]["value"],b); self.assertEqual(row["target"]["value"],tb)
            bad=copy.deepcopy(plan); bad["outcomes"][1]["outcome"]="retained"
            with self.assertRaises(ValueError): verify_plan(bad,s,t,**k)
            bad=copy.deepcopy(plan); bad["outcomes"][1]["semantic_relation"]="fake"
            with self.assertRaises(ValueError): verify_plan(bad,s,t,**k)
        s,t,k=fixture(); del k["roles"]["router_A"]
        row=synthesize(s,t,**k)["outcomes"][1]
        self.assertEqual((row["outcome"],row["semantic_relation"]),("failed_contrast","unmapped"))

    def test_request_order_does_not_change_primary_or_semantic_relation(self):
        s,t,k=fixture()
        s=World(s.id,s.relations+(Relation("e","second_condition",("router_A",),True,"source"),))
        t=World(t.id,t.relations+(Relation("te","second_condition",("router_B",),False,"target"),))
        k["contrasts"]=[("a","b"),("e","b")]
        p=synthesize(s,t,**k); k["contrasts"].reverse(); q=synthesize(s,t,**k)
        for field in ("outcome","semantic_relation"):
            self.assertEqual(p["outcomes"][1][field],q["outcomes"][1][field])
        self.assertEqual(p["unresolved"],q["unresolved"])
        self.assertEqual(p["review_required"],q["review_required"])
        self.assertEqual(p["outcomes"][1]["contrast_requests"],list(reversed(q["outcomes"][1]["contrast_requests"])))

    def test_no_request_preserves_classification(self):
        for b,tb,status,relation in [(True,True,"retained","retained"),
                                     (None,True,"source_unknown","source_unknown"),
                                     (True,None,"target_unknown","target_unknown"),
                                     (True,False,"unresolved_conflict","opposed")]:
            s,t,k=fixture(b=b,tb=tb); k["contrasts"]=[]
            row=synthesize(s,t,**k)["outcomes"][1]
            self.assertEqual((row["outcome"],row["semantic_relation"]),(status,relation))
            self.assertNotIn("contrast_requests",row)

    def test_three_request_aggregate_oracle(self):
        counts=[0,0,0,0]
        for bits in itertools.product([False,True,None],repeat=8):
            a,ta,e,te,f,tf,b,tb=bits
            s=World("s",tuple(Relation(k,k,("X",),v,"synthetic")
                              for k,v in zip("aefb",(a,e,f,b))))
            t=World("t",tuple(Relation("t"+k,k,("Y",),v,"synthetic")
                              for k,v in zip("aefb",(ta,te,tf,tb))))
            plan=synthesize(s,t,roles={"X":"Y"},contrasts=[(k,"b") for k in "aef"])
            row=plan["outcomes"][-1]
            n=sum(set([(left,b),(right,tb)]) >= {(True,False),(True,True)}
                  for left,right in [(a,ta),(e,te),(f,tf)])
            counts[n]+=1
            expected=("failed_contrast" if n==0 else "witnessed_contrast" if n==3
                      else "partially_witnessed_contrast")
            self.assertEqual(row["outcome"],expected)
            self.assertEqual(len(plan["derived"]),n)
            self.assertEqual("b" in plan["unresolved"],n<3)
            self.assertIn("b",plan["review_required"])
        self.assertEqual(counts,[6127,384,48,2])

if __name__ == "__main__":
    unittest.main()
