"""Reproduce the initial measurements; no LLM/API or external services required."""
from pathlib import Path
import itertools
import json
import sys
import time
import statistics
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sce import __version__
from sce.engine import Program, Fact, Rule, evaluate, intervene, canonical, State
from sce.legacy import factorize, expand

def main():
    facts=[];rules=[]
    for i in range(100):
        x=f"x{i}";y=f"y{i}"; a=f"a{i}";b=f"b{i}";c=f"c{i}";d=f"d{i}"
        facts.extend([Fact(x,True,"hypothesis","synthetic branch",x),Fact(y,False,"hypothesis","synthetic branch",y)])
        rules.extend([Rule(a,"and",(x,y),a),Rule(b,"not",(a,),b),Rule(c,"copy",(b,),c),Rule(d,"copy",(x,),d)])
    p=Program("synthetic_disjoint_branches",tuple(facts),tuple(rules))
    before,full_count=evaluate(p)
    tx={"id":"benchmark","expected_state_sha256":before.sha256,
        "changes":[{"id":"x52","old":True,"new":False}]}
    after,trace=intervene(before,tx)
    inputs={f.id:after.values[f.id] for f in p.facts}
    full,oracle_count=evaluate(p,inputs,kind="counterfactual",interventions=("benchmark",))
    assert after.to_dict()==full.to_dict()
    inc_time=[];full_time=[]
    for _ in range(30):
        t=time.perf_counter(); intervene(before,tx); inc_time.append(time.perf_counter()-t)
        t=time.perf_counter(); evaluate(p,inputs,kind="counterfactual",interventions=("benchmark",)); full_time.append(time.perf_counter()-t)
    rows=[{"id":f"r{i}", "left":f"entity{i%13}", "right":f"entity{(i+1)%13}", "operator":"related", "status":"hypothesis", "source":"synthetic scenario"} for i in range(65)]
    factored=factorize(rows)
    assert expand(factored)==rows
    return {"version":__version__,"experiment":"disjoint-branches-v1","python":sys.version.split()[0],
        "input_count":len(p.facts),"rule_count":len(p.rules),
        "full_rule_evaluations":oracle_count,"incremental_rule_evaluations":len(trace["evaluated_rules"]),
        "changed_node_count":len(trace["changed"]),"unchanged_node_count":len(after.values)-len(trace["changed"]),
        "full_and_incremental_equal":after.to_dict()==full.to_dict(),"timing_repetitions":30,
        "median_incremental_ms":round(statistics.median(inc_time)*1000,3),
        "median_full_ms":round(statistics.median(full_time)*1000,3),
        "synthetic_relations":{"rows":len(rows),"flat_json_bytes":len(canonical(rows)),
                  "factored_json_bytes":len(canonical(factored)),"exact_roundtrip":True},
        "limits":["Synthetic graph favors localized edits; not representative of entire manuscripts.",
                  "Both paths use standard DAG algorithms; no distinctive Reasoning Unit result.",
                  "Topology, hashing, snapshot copying and diffing still scan global state; rule counts do not measure total cost.",
                  "Synthetic byte counts include all preserved row metadata; not model token counts or net compression against original prose.",
                  "No LLM comparator, automatic extraction, semantic fidelity or prose voice improvement measured."]}
if __name__=="__main__": print(json.dumps(main(),indent=2))
