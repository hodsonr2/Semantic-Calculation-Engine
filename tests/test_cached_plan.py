import json
from pathlib import Path
import unittest
from sce.engine import Program, State, evaluate, intervene, compare, Rule

ROOT=Path(__file__).resolve().parents[1]

class CachedPlanTests(unittest.TestCase):
    def test_cached_program_does_not_leak_mutable_serialization(self):
        program=Program.from_dict(json.loads((ROOT/'fixtures/estate.json').read_text()))
        h=program.sha256
        exported=program.to_dict()
        exported['facts'][0]['value']=False
        exported['rules'][0]['args'][0]='bad'
        self.assertEqual(program.sha256,h)
        self.assertTrue(program.facts[0].value)
        self.assertEqual(program.rules[0].args[0],'letter_valid')
        order,children=program.topology()
        with self.assertRaises(TypeError): children['letter_valid']=()
        with self.assertRaises(TypeError): program.rule_index['x']=program.rules[0]
        with self.assertRaises(TypeError): program.ranks['x']=0
        self.assertIs(program.topology()[0],order)
        self.assertIsInstance(program.node_ids,frozenset)
        args=['a'];r=Rule('x','copy',args,'x');args.append('b')
        self.assertEqual(r.args,('a',))

    def test_incremental_trace_equals_complete_diff(self):
        p=Program.from_dict(json.loads((ROOT/'fixtures/estate.json').read_text()))
        s,_=evaluate(p)
        tx={'id':'test','expected_state_sha256':s.sha256,'changes':[{'id':'debt_paid','old':False,'new':True},{'id':'storm','old':True,'new':False}]}
        after,trace=intervene(s,tx)
        self.assertEqual(trace['changed'],compare(s,after))
        self.assertEqual(State.from_dict(p,after.to_dict()).sha256,after.sha256)
        exposed=after.to_dict();exposed['values']['storm']=True
        self.assertFalse(after.values['storm'])
        ids=["example"]
        separate=State(p,after.values,"counterfactual",ids)
        ids.append("mutated")
        self.assertEqual(separate.interventions,("example",))

if __name__=='__main__': unittest.main()
