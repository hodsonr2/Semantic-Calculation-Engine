import itertools
import random
import unittest
from sce.engine import Fact, Rule, Program, evaluate, intervene
from sce.zeros import search_zeros
from sce.zeros_factorized import search_factorized_zeros, editable_support


def model(facts, rules):
    return evaluate(Program("synthetic_adapter",
                            tuple(Fact(i, v, "hypothesis", "synthetic", i) for i,v in facts.items()),
                            tuple(Rule(i, op, args, i) for i,op,args in rules)))[0]


def request(s, domains, constraints, **extra):
    return {"expected_state_sha256":s.sha256, "domains":domains,
            "constraints":[{"id":i,"value":v} for i,v in constraints.items()], **extra}


def family_digest(r):
    if not r["verified_product_valid"]:
        return set()
    return {tuple(sorted(zip((i for f in r["factors"] for i in f["variables"]),
                             (v for vs in vals for v in vs))))
            for vals in itertools.product(*(f["selected_assignments"] for f in r["factors"]))}


def sk_and(a,b):
    return False if a is False or b is False else None if a is None or b is None else True


def sk_or(a,b):
    return True if a is True or b is True else None if a is None or b is None else False


class FactorizedZerosTests(unittest.TestCase):
    def test_signed_interaction_ties_and_fixed_gate(self):
        def setup(u):
            return model(dict(A=False,B=False,C=False,D=False,U=u), [
                ("nA","not",("A",)),("nB","not",("B",)),("ab","and",("A","B")),
                ("nab","and",("nA","nB")),("eq1","or",("ab","nab")),
                ("nC","not",("C",)),("nD","not",("D",)),("cd","and",("C","D")),
                ("ncd","and",("nC","nD")),("eq2","or",("cd","ncd"))])
        domains=dict.fromkeys("ABCD",[False,True])
        for u in [True,None,False]:
            s=setup(u)
            q=request(s,domains,dict(eq1=True,eq2=True,U=True),
                      interactions=[{"ids":["B","C"],"coefficient":-4}],project=["A","D"],max_solutions=1)
            r=search_factorized_zeros(s,q)
            self.assertEqual(r["components"],[list("ABCD")])
            self.assertEqual(r["constraint_support"],{"eq1":["A","B"],"eq2":["C","D"],"U":[]})
            self.assertEqual(r["verified_count"],4 if u is True else 0)
            self.assertEqual(r["unresolved_count"],4 if u is None else 0)
            self.assertEqual(r["selected_count"],2 if u is True else 0)
            self.assertEqual(r["status"],"verified_zeros" if u is True else "no_verified_zero_unresolved" if u is None else "infeasible_in_declared_domains")
            if u is True:
                self.assertEqual(family_digest(r),{tuple(zip("ABCD",[False]*4)),tuple(zip("ABCD",[True]*4))})
                self.assertEqual(r["minimum_score_seen"],0)
                self.assertTrue(r["solutions_truncated"])
                self.assertEqual(r["projection"]["A"]["observed_options"],[False,True])
                self.assertEqual(r["projection"]["D"]["observed_options"],[False,True])
                split=search_factorized_zeros(s,{**q,"interactions":[]})
                self.assertEqual(split["components"],[list("AB"),list("CD")])
                self.assertEqual(split["selected_count"],1)
                limited=search_factorized_zeros(s,q,max_states_per_component=15)
                self.assertEqual(limited["status"],"incomplete_search")
                self.assertFalse(limited["optimality_proven"])
                self.assertFalse(limited["selected_count_complete"])
                self.assertIsNone(limited["verified_count"])

    def test_projection_scope_and_empty_domains(self):
        s=model(dict(x=False,y=False,ok=True,u=None),[
            ("nx","not",("x",)),("tx","or",("x","nx")),("q","and",("tx","y")),
            ("ux","or",("u","x"))])
        q=request(s,{"x":[False,True],"y":[False,True]},{"ok":True},
                  objective="all",project=["tx","u"],max_solutions=1)
        r=search_factorized_zeros(s,q)
        self.assertEqual(r["components"],[["x"],["y"]])
        self.assertEqual(r["selected_count"],4)
        self.assertTrue(r["projection"]["tx"]["known_invariant"])
        self.assertEqual(r["projection"]["u"]["observed_options"],[None])
        with self.assertRaises(ValueError):
            search_factorized_zeros(s,{**q,"project":["q"]})
        self.assertEqual(search_factorized_zeros(s,request(s,{},{"ok":True}))["selected_count"],1)
        self.assertEqual(search_factorized_zeros(s,request(s,{},{"u":True}))["unresolved_count"],1)
        self.assertEqual(search_factorized_zeros(s,request(s,{},{"ok":False,"u":True}))["unresolved_count"],0)
        self.assertEqual(search_factorized_zeros(s,request(s,q["domains"],{"ux":True},objective="all"))["unresolved_count"],2)

    def test_product_does_not_expand_global_family(self):
        facts=dict.fromkeys((f"x{i:03}" for i in range(100)),False)
        facts["ok"]=True
        s=model(facts,[])
        d={i:[False,True] for i in facts if i!="ok"}
        r=search_factorized_zeros(s,request(s,d,{"ok":True},weights=dict.fromkeys(d,0),max_solutions=1))
        self.assertEqual(r["selected_count"],2**100)
        self.assertEqual(r["counts"]["local_assignments_evaluated"],200)
        self.assertEqual(r["counts"]["representation_rows"],200)
        self.assertEqual(len(r["solutions"]),1)
        self.assertTrue(r["solutions_truncated"])

    def test_random_exact_parity(self):
        rng=random.Random(20270101)
        for n in range(80):
            initial={i:rng.choice([True,False,None]) for i in "abcd"}
            s=model(initial,[("ab","or",("a","b")),("cd","and",("c","d"))])
            d={i:rng.choice([[False],[True],[None],[False,True,None]]) for i in initial}
            w={i:rng.randrange(4) for i in d}
            terms=[{"ids":["b","c"],"coefficient":rng.randint(-5,5)}] if n%2 else []
            goals={"ab":rng.choice([True,False]),"cd":rng.choice([True,False])}
            valid=[];unresolved=0
            for vs in itertools.product(*(d[i] for i in "abcd")):
                a=dict(zip("abcd",vs));v={"ab":sk_or(a["a"],a["b"]),"cd":sk_and(a["c"],a["d"])}
                if any(v[i] is not None and v[i] is not goals[i] for i in goals): continue
                if None in v.values(): unresolved+=1;continue
                bits={i:int(a[i] is not initial[i]) for i in a}
                cost=sum(w[i]*bits[i] for i in a)+sum(t["coefficient"]*bits["b"]*bits["c"] for t in terms)
                valid.append((cost,tuple(sorted(a.items()))))
            for objective in ("minimum_cost","all"):
                q=request(s,d,goals,weights=w,interactions=terms,objective=objective,project=list("abcd"))
                r=search_factorized_zeros(s,q)
                plain=search_zeros(s,q)
                best=min((x[0] for x in valid),default=None)
                selected={a for cost,a in valid if objective=="all" or cost==best}
                self.assertEqual(family_digest(r),selected)
                self.assertEqual(r["verified_count"],len(valid))
                self.assertEqual(r["unresolved_count"],unresolved)
                self.assertEqual(r["minimum_score_seen"],best)
                self.assertEqual(r["selected_count"],plain["selected_count"])
                self.assertEqual(r["projection"],plain["projection"])
                for row in r["solutions"]:
                    tx=row["transaction"]
                    candidate=intervene(s,tx)[0] if tx else s
                    self.assertEqual(candidate.sha256,row["candidate_sha256"])
                    self.assertEqual({i:candidate.values[i] for i in goals},goals)
                    self.assertIn((row["score"],tuple(sorted(row["assignment"].items()))),valid)

    def test_reject_stale_budgets_and_bad_scope(self):
        s=model({"a":False,"ok":True},[])
        q=request(s,{"a":[False,True]},{"ok":True})
        for patch in [{"expected_state_sha256":"bad"},{"max_evaluations":1},{"domains":{"ok":[1]}},
                      {"weights":{"unknown":1}},{"max_solutions":False},{"unknown_override":True}]:
            with self.assertRaises(ValueError):
                search_factorized_zeros(s,{**q,**patch})
        for cap in (False,0,2.5):
            with self.assertRaises(ValueError):
                search_factorized_zeros(s,q,max_states_per_component=cap)


if __name__=="__main__":
    unittest.main()
