import copy
import itertools
import json
from pathlib import Path
import unittest
from sce.engine import Program, State, evaluate, intervene, compare, alternatives, reconstruct

ROOT = Path(__file__).resolve().parents[1]
raw = json.loads((ROOT/"fixtures/estate.json").read_text())
P = Program.from_dict(raw)

# Independent specification: enumerate all possible completions of missing inputs,
# then evaluate the intended Boolean scenario. In this particular graph all
# output formulas are unate, so strong Kleene results agree with this oracle.
def oracle(inputs):
    names = list(inputs)
    completions = []
    for vals in itertools.product(*[(False, True) if inputs[n] is None else (inputs[n],) for n in names]):
        v = dict(zip(names, vals))
        authorized = v["letter_valid"] and v["witness_present"]
        blocked = not v["debt_paid"] or v["storm"]
        completions.append({**v, "transfer_authorized":authorized,
                            "debt_outstanding":not v["debt_paid"],
                            "transfer_blocked":blocked, "no_block":not blocked,
                            "transfer_can_proceed":authorized and not blocked,
                            "road_closed":v["storm"]})
    return {i: completions[0][i] if all(v[i] == completions[0][i] for v in completions) else None
            for i in completions[0]}

def tx(state, *changes, name="edit"):
    return {"id":name,"expected_state_sha256":state.sha256,
            "changes":[{"id":i,"old":state.values[i],"new":v} for i,v in changes]}

class EngineTests(unittest.TestCase):
    def test_exhaustive_independent_oracle_and_local_edits(self):
        names = [x.id for x in P.facts]
        n = 0
        for values in itertools.product([False,True,None], repeat=len(names)):
            inputs = dict(zip(names, values))
            before, _ = evaluate(P, inputs, kind="counterfactual")
            self.assertEqual(dict(before.values), oracle(inputs))
            for i in names:
                for v in [False,True,None]:
                    if v is inputs[i]: continue
                    after, trace = intervene(before, tx(before,(i,v)))
                    new = {**inputs,i:v}
                    expected = oracle(new)
                    self.assertEqual(dict(after.values), expected)
                    full,_ = evaluate(P, new, kind="counterfactual", interventions=("edit",))
                    self.assertEqual(after.to_dict(), full.to_dict())
                    self.assertEqual(set(trace["changed"]), {k for k in expected if before.values[k] is not expected[k]})
                    n+=1
        self.assertEqual(n,648)

    def test_multi_input_and_order_independent(self):
        s,_ = evaluate(P)
        a,ta = intervene(s,tx(s,("storm",False),("debt_paid",True)))
        b,tb = intervene(s,tx(s,("debt_paid",True),("storm",False)))
        self.assertEqual(a.to_dict(),b.to_dict())
        self.assertEqual(ta,tb)
        self.assertTrue(a.values["transfer_can_proceed"])

    def test_local_change_stops_at_unchanged_output(self):
        s,_ = evaluate(P)
        a,t = intervene(s,tx(s,("letter_valid",False)))
        self.assertEqual(t["evaluated_rules"],["transfer_authorized","transfer_can_proceed"])
        self.assertEqual(set(t["changed"]),{"letter_valid","transfer_authorized"})
        self.assertEqual(s.values["letter_valid"],True)
        self.assertEqual(a.values["road_closed"], True)

    def test_missing_information_remains_unknown(self):
        s,_ = evaluate(P)
        a,_ = intervene(s,tx(s,("letter_valid",None)))
        self.assertIsNone(a.values["transfer_authorized"])
        self.assertFalse(a.values["transfer_can_proceed"]) # known blocking cause
        self.assertEqual(reconstruct(a)[0]["status"],"counterfactual input")
        self.assertEqual(reconstruct(a)[1]["status"],"observation")

    def test_alternatives_preserve_disagreement(self):
        s,_ = evaluate(P)
        a,_ = intervene(s,tx(s,("letter_valid",False),name="not genuine"))
        result=alternatives({"authentic":s,"not authentic":a})
        self.assertFalse(result["transfer_authorized"]["invariant"])
        self.assertEqual(result["transfer_authorized"]["branches"],{"authentic":True,"not authentic":False})
        self.assertTrue(result["road_closed"]["invariant"])
        self.assertIs(result["road_closed"]["consensus_value"],True)

    def test_snapshot_roundtrip_and_tampering(self):
        s,_ = evaluate(P)
        a,_ = intervene(s,tx(s,("letter_valid",None)))
        self.assertEqual(State.from_dict(P,a.to_dict()).sha256,a.sha256)
        bad=a.to_dict(); bad["values"]["road_closed"]=False
        with self.assertRaisesRegex(ValueError,"derived state mismatch"): State.from_dict(P,bad)
        bad=a.to_dict(); bad["program_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"wrong program"): State.from_dict(P,bad)

    def test_reject_invalid_edits_without_mutation(self):
        s,_ = evaluate(P); before=s.sha256
        valid=tx(s,("storm",False))
        cases=[]
        bad=copy.deepcopy(valid); bad["expected_state_sha256"]="0"*64; cases.append(bad)
        bad=copy.deepcopy(valid); bad["changes"][0]["old"]=False; cases.append(bad)
        bad=copy.deepcopy(valid); bad["changes"][0]["new"]=True; cases.append(bad)
        bad=copy.deepcopy(valid); bad["changes"].append(bad["changes"][0]); cases.append(bad)
        bad=copy.deepcopy(valid); bad["changes"][0]["id"]="road_closed"; cases.append(bad)
        bad=copy.deepcopy(valid); bad["changes"][0]["new"]=1; cases.append(bad)
        bad=copy.deepcopy(valid); bad["changes"]=[]; cases.append(bad)
        for bad in cases:
            with self.assertRaises(ValueError): intervene(s,bad)
            self.assertEqual(s.sha256,before)
        after,_=intervene(s,valid)
        with self.assertRaises(ValueError): intervene(after,valid)

    def test_program_validation(self):
        for mode in ("cycle","duplicate","undefined","bad_op","bad_value","bad_status"):
            bad=copy.deepcopy(raw)
            if mode=="cycle": bad["rules"][0]["args"][0]="transfer_can_proceed"
            elif mode=="duplicate": bad["rules"][0]["id"]="storm"
            elif mode=="undefined": bad["rules"][0]["args"][0]="missing"
            elif mode=="bad_op": bad["rules"][0]["op"]="magic"
            elif mode=="bad_value": bad["facts"][0]["value"]=1
            else: bad["facts"][0]["status"]="validated_by_repetition"
            with self.assertRaises(ValueError): Program.from_dict(bad)

    def test_cross_project_snapshot_rejected(self):
        s,_=evaluate(P)
        data=copy.deepcopy(raw); data["project"]="different_project"
        with self.assertRaises(ValueError): State.from_dict(Program.from_dict(data),s.to_dict())

if __name__=="__main__": unittest.main()
