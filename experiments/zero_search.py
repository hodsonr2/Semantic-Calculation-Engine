"""Compare exact zero search with exhaustive complete-state evaluation."""
import itertools
import json
import statistics
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sce.engine import Fact, Rule, Program, evaluate
from sce.zeros import search_zeros

def chain(n):
    ids=[f"x{i:02}" for i in range(n)]
    facts=[Fact(i,True,"hypothesis","synthetic chain",i) for i in ids]
    rules=[];constraints=[]
    for j,(a,b) in enumerate(zip(ids,ids[1:])):
        na,nb=f"na{j}",f"nb{j}";both,neither,eq=f"both{j}",f"neither{j}",f"eq{j}"
        rules.extend([Rule(na,"not",(a,),na),Rule(nb,"not",(b,),nb),
                      Rule(both,"and",(a,b),both),Rule(neither,"and",(na,nb),neither),
                      Rule(eq,"or",(both,neither),eq)])
        constraints.append({"id":eq,"value":True})
    p=Program("agreeing_chain",tuple(facts),tuple(rules));s,_=evaluate(p)
    domains={i:[True,False] for i in ids};domains[ids[0]]=[False]
    req={"expected_state_sha256":s.sha256,"domains":domains,"constraints":constraints,
         "objective":"all","project":ids,"max_evaluations":1000000}
    return p,s,ids,req

def brute(p,s,ids,req):
    evaluated=rule_count=0;solutions=[]
    for values in itertools.product(*(req["domains"][i] for i in ids)):
        a=dict(zip(ids,values));candidate,count=evaluate(p,a,kind="counterfactual")
        evaluated+=1;rule_count+=count
        if all(candidate.values[c["id"]] is c["value"] for c in req["constraints"]):
            solutions.append(a)
    return evaluated,rule_count,solutions

def main():
    output=[]
    for n in (8,12,16):
        p,s,ids,req=chain(n)
        # Independent closed-form oracle for this particular chain: all must
        # equal first input, which is forced False.
        expected=[dict.fromkeys(ids,False)]
        bt=[];st=[]
        for _ in range(3):
            t=time.perf_counter();bn,br,bs=brute(p,s,ids,req);bt.append((time.perf_counter()-t)*1000)
            t=time.perf_counter();r=search_zeros(s,req);st.append((time.perf_counter()-t)*1000)
            assert bs==expected==[x["assignment"] for x in r["solutions"]]
            assert r["search_exhausted"]
            assert all(x["known_invariant"] and x["observed_options"]==[False] for x in r["projection"].values())
        output.append({"variables":n,"complete_assignments_baseline":bn,"full_rule_evaluations":br,
            "solver_evaluated_partial_or_complete":r["counts"]["evaluated_states"],"solver_rule_evaluations":r["counts"]["rule_evaluations"],
            "pruned_subtrees":r["counts"]["constraint_pruned_subtrees"],"zero_count":r["selected_count"],
            "score":r["minimum_score_seen"],"exact_matches_independent_oracle":True,
            "exhaustive_median_ms":round(statistics.median(bt),3),"solver_median_ms":round(statistics.median(st),3)})
    return {"version":"0.1.2","cases":output,"repetitions":3,
      "prediction_met_12_variables":output[1]["solver_evaluated_partial_or_complete"]<output[1]["complete_assignments_baseline"]*.1,
      "limits":["Structured synthetic chain strongly favors pruning; worst-case search remains exponential.",
                "Exhaustive baseline uses same graph evaluation; closed-form independent oracle confirms result.",
                "A specialized equality-chain algorithm is better than either generic method; no unique novel architecture claim.",
                "Projection eliminates variables only for single-node possible values; it loses joint correlations and is not a lossless compression.",
                "Nonlinear score correctness tested against exhaustive independent integer-polynomial oracle; no learned costs, semantic extraction or prose evaluation."]}
if __name__=="__main__": print(json.dumps(main(),indent=2))
