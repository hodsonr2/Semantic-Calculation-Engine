import itertools
import random
import unittest
from sce.engine import Program, Fact, Rule, evaluate, intervene
from sce.zeros import search_zeros

def fact(i,val=False):
    return Fact(i,val,"hypothesis","synthetic",i)

def base(facts,rules):
    p=Program("synthetic_zero_search",tuple(facts),tuple(rules))
    return evaluate(p)[0]

def request(s,domains,constraints,**kwargs):
    return {"expected_state_sha256":s.sha256,"domains":domains,
            "constraints":[{"id":i,"value":v} for i,v in constraints.items()],**kwargs}

def solution_set(r):
    return {tuple(sorted(x["assignment"].items())) for x in r["solutions"]}

class ZeroTests(unittest.TestCase):
    def test_two_equal_minima_and_nonlinear_preference(self):
        s=base([fact("a"),fact("b"),fact("c")],[Rule("eligible","or",("a","b","c"),"eligible")])
        req=request(s,{"a":[False,True],"b":[False,True],"c":[False,True]},{"eligible":True})
        result=search_zeros(s,req)
        self.assertTrue(result["optimality_proven"])
        self.assertEqual(result["minimum_score_seen"],1)
        self.assertEqual(result["selected_count"],3)
        # Joint change gets a nonlinear discount: a+b cost 2-2=0, vs c alone cost 1.
        req["interactions"]=[{"ids":["a","b"],"coefficient":-2}]
        result=search_zeros(s,req)
        self.assertEqual(result["minimum_score_seen"],0)
        self.assertEqual(solution_set(result),{(("a",True),("b",True),("c",False))})
        after,_=intervene(s,result["solutions"][0]["transaction"])
        self.assertTrue(after.values["eligible"])
        self.assertEqual(after.sha256,result["solutions"][0]["candidate_sha256"])

    def test_pair_constraint_forces_joint_edit(self):
        s=base([fact("a",True),fact("b",True)],[
            Rule("na","not",("a",),"na"),Rule("nb","not",("b",),"nb"),
            Rule("both","and",("a","b"),"both"),Rule("neither","and",("na","nb"),"neither"),
            Rule("agree","or",("both","neither"),"agree")])
        r=search_zeros(s,request(s,{"a":[False],"b":[False,True]},{"agree":True}))
        self.assertEqual(r["minimum_score_seen"],2)
        self.assertEqual(solution_set(r),{(("a",False),("b",False))})
        self.assertEqual(r["selected_count"],1)

    def test_unknown_is_not_zero_and_no_false_infeasibility(self):
        s=base([fact("a",None),fact("b",False)],[Rule("r","or",("a","b"),"r")])
        r=search_zeros(s,request(s,{"b":[False]},{"r":True}))
        self.assertEqual(r["status"],"no_verified_zero_unresolved")
        self.assertEqual(r["counts"]["unresolved_leaves"],1)
        self.assertFalse(r["optimality_proven"])
        good=search_zeros(s,request(s,{"b":[True]},{"r":True}))
        self.assertEqual(good["status"],"verified_zeros")
        after,_=intervene(s,good["solutions"][0]["transaction"])
        self.assertIsNone(after.values["a"]) # never invent source fact

    def test_impossible_budget_and_storage_cap(self):
        s=base([fact("a"),fact("b")],[Rule("r","and",("a","b"),"r")])
        impossible=search_zeros(s,request(s,{"a":[False],"b":[False,True]},{"r":True}))
        self.assertEqual(impossible["status"],"infeasible_in_declared_domains")
        incomplete=search_zeros(s,request(s,{"a":[False,True],"b":[False,True]},{"r":True},max_evaluations=1))
        self.assertFalse(incomplete["search_exhausted"])
        self.assertFalse(incomplete["optimality_proven"])
        self.assertEqual(incomplete["status"],"incomplete_search")
        capped=search_zeros(s,request(s,{"a":[False,True],"b":[False,True]},{"r":False},objective="all",max_solutions=1))
        self.assertTrue(capped["search_exhausted"])
        self.assertTrue(capped["solutions_truncated"])
        self.assertEqual(capped["selected_count"],3)

    def test_noop_candidate_valid_and_invalid_scope_rejected(self):
        s=base([fact("a",True),fact("b",False)],[Rule("r","or",("a","b"),"r")])
        r=search_zeros(s,request(s,{},{"r":True}))
        self.assertEqual(r["minimum_score_seen"],0)
        self.assertIsNone(r["solutions"][0]["transaction"])
        for domains,constraints,extra in [({"r":[True]},{"r":True},{}),
            ({"a":[1]},{"r":True},{}),({"a":[False,False]},{"r":True},{}),
            ({"a":[False]},{"r":None},{}),({"a":[False]},{"r":True},{"weights":{"b":1}}),
            ({"a":[False]},{"r":True},{"interactions":[{"ids":["a","b"],"coefficient":-1}]}),
            ({"a":[False]},{"r":True},{"expected_state_sha256":"bad"})]:
            req=request(s,domains,constraints,**extra)
            with self.assertRaises(ValueError): search_zeros(s,req)

    def test_independent_exhaustive_random_nonlinear_cases(self):
        # Independent oracle: direct Boolean expression, integer polynomial and exhaustive
        # enumeration, no call to the engine's rules or pruning.
        rng=random.Random(127)
        names=("a","b","c","d")
        for _ in range(60):
            orig={i:rng.choice([False,True]) for i in names}
            s=base([fact(i,v) for i,v in orig.items()],[
                Rule("ab","or",("a","b"),"ab"),Rule("cd","and",("c","d"),"cd"),
                Rule("gate","and",("ab","cd"),"gate")])
            domains={i:rng.choice([[False],[True],[False,True]]) for i in names}
            weights={i:rng.randrange(4) for i in names}
            coef=rng.randint(-5,5);triple=rng.randint(-5,5);target=rng.choice([True,False])
            terms=[{"ids":["a","b"],"coefficient":coef},{"ids":["b","c","d"],"coefficient":triple}]
            expected=[]
            for vs in itertools.product(*(domains[i] for i in names)):
                v=dict(zip(names,vs))
                if ((v["a"] or v["b"]) and (v["c"] and v["d"])) is not target: continue
                d={i:int(v[i]!=orig[i]) for i in names}
                score=sum(weights[i]*d[i] for i in names)+coef*d["a"]*d["b"]+triple*d["b"]*d["c"]*d["d"]
                expected.append((score,tuple(sorted(v.items()))))
            req=request(s,domains,{"gate":target},weights=weights,interactions=terms)
            result=search_zeros(s,req)
            if not expected:
                self.assertEqual(result["status"],"infeasible_in_declared_domains")
                continue
            best=min(x[0] for x in expected)
            self.assertEqual(result["minimum_score_seen"],best)
            self.assertEqual(solution_set(result),{v for score,v in expected if score==best})
            self.assertTrue(result["optimality_proven"])
            all_result=search_zeros(s,{**req,"objective":"all"})
            self.assertEqual(solution_set(all_result),{v for _,v in expected})
            self.assertEqual(all_result["selected_count"],len(expected))

    def test_projection_uses_all_selected_leaves_despite_storage_cap(self):
        s=base([fact("a"),fact("b")],[Rule("r","or",("a","b"),"r")])
        req=request(s,{"a":[False,True],"b":[False,True]},{"r":True},project=["a","b","r"],max_solutions=1)
        result=search_zeros(s,req)
        self.assertTrue(result["solutions_truncated"])
        self.assertEqual(result["selected_count"],2)
        self.assertEqual(result["projection"]["a"]["observed_options"],[False,True])
        self.assertTrue(result["projection"]["r"]["known_invariant"])
        self.assertFalse(result["projection"]["a"]["known_invariant"])
        incomplete=search_zeros(s,{**req,"max_evaluations":1})
        self.assertFalse(incomplete["projection"]["r"]["options_complete"])
        self.assertFalse(incomplete["projection"]["r"]["known_invariant"])
        # Marginals deliberately omit joint correlation: a and b each possible, but
        # they cannot both be true/false at minimum Hamming score.
        self.assertEqual(result["minimum_score_seen"],1)

    def test_projection_resets_when_better_solution_found(self):
        s=base([fact("a"),fact("b")],[Rule("r","or",("a","b"),"r")])
        result=search_zeros(s,request(s,{"a":[False,True],"b":[False,True]},{"r":True},
            weights={"a":1,"b":2},project=["a","b","r"],max_solutions=1))
        self.assertEqual(result["selected_count"],1)
        self.assertEqual(result["projection"]["a"]["observed_options"],[True])
        self.assertEqual(result["projection"]["b"]["observed_options"],[False])

    def test_all_three_valued_domains_against_independent_world_completions(self):
        s=base([fact("a",None),fact("b",True)],[Rule("r","and",("a","b"),"r")])
        for target in (True,False):
            expected=set()
            for a,b in itertools.product([False,True,None],repeat=2):
                outcomes=[x and y for x in ([False,True] if a is None else [a])
                          for y in ([False,True] if b is None else [b])]
                if all(x is target for x in outcomes):
                    expected.add((("a",a),("b",b)))
            result=search_zeros(s,request(s,{"a":[False,True,None],"b":[False,True,None]},{"r":target},objective="all"))
            self.assertEqual(solution_set(result),expected)

if __name__=="__main__": unittest.main()
