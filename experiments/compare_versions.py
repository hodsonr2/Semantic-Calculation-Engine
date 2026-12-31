"""Compare an explicitly retrieved prior engine with this checkout.

Usage: python experiments/compare_versions.py /path/to/prior/sce/engine.py
Each case holds the graph, edit, Python process, repetitions and snapshot hash
work fixed. Both branches start with a warmed model and base snapshot.
"""
import argparse
import importlib.util
import json
import statistics
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import sce.engine as candidate

def load_prior(path):
    spec=importlib.util.spec_from_file_location("sce_prior_reference",path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module

def fixture(module,n,dense):
    facts=[];rules=[]
    if dense:
        facts.append(module.Fact("gate",True,"hypothesis","synthetic case","gate"))
    for i in range(n):
        a,b,c,d=(f"{k}{i}" for k in "abcd")
        if dense:
            rules.extend([module.Rule(a,"copy",("gate",),a),module.Rule(b,"not",(a,),b),
                          module.Rule(c,"copy",(b,),c),module.Rule(d,"copy",(c,),d)])
        else:
            x,y=f"x{i}",f"y{i}"
            facts.extend([module.Fact(x,True,"hypothesis","synthetic case",x),
                          module.Fact(y,False,"hypothesis","synthetic case",y)])
            rules.extend([module.Rule(a,"and",(x,y),a),module.Rule(b,"not",(a,),b),
                          module.Rule(c,"copy",(b,),c),module.Rule(d,"copy",(x,),d)])
    return module.Program(f"benchmark-{dense}-{n}",tuple(facts),tuple(rules))

def prepare(module,n,dense):
    t=time.perf_counter_ns()
    p=fixture(module,n,dense)
    s,count=module.evaluate(p)
    i="gate" if dense else f"x{n//2}"
    tx={"id":"bench","expected_state_sha256":s.sha256,
        "changes":[{"id":i,"old":True,"new":False}]}
    initialization=(time.perf_counter_ns()-t)/1e6
    after,trace=module.intervene(s,tx)
    vals={f.id:after.values[f.id] for f in p.facts}
    full,full_count=module.evaluate(p,vals,kind="counterfactual",interventions=("bench",))
    assert full.to_dict()==after.to_dict()
    assert module.compare(s,after)==trace["changed"]
    def inc():
        result,tr=module.intervene(s,tx)
        # Include hashing the new snapshot: it is needed for later transactions.
        return result.sha256
    def rebuild():
        result,_=module.evaluate(p,vals,kind="counterfactual",interventions=("bench",))
        return result.sha256
    assert inc()==rebuild()==after.sha256
    return initialization,after.to_dict(),trace,count,inc,rebuild

def stats(values):
    return {"median_ms":round(statistics.median(values),4),
            "min_ms":round(min(values),4),"max_ms":round(max(values),4)}

def run(prior,n,dense,reps):
    old=prepare(prior,n,dense)
    new=prepare(candidate,n,dense)
    assert old[1:4]==new[1:4], "versions disagree on snapshots, trace or rule count"
    methods={"prior_incremental":old[4], "new_incremental":new[4],
             "prior_full":old[5], "new_full":new[5]}
    times={k:[] for k in methods}
    order=list(methods)
    for r in range(reps):
        for k in order[r%len(order):]+order[:r%len(order)]:
            t=time.perf_counter_ns();methods[k]();times[k].append((time.perf_counter_ns()-t)/1e6)
    measurements={k:stats(v) for k,v in times.items()}
    return {"branches":n,"dense":dense,"rules":old[3],
        "evaluated_incremental":len(old[2]["evaluated_rules"]),
        "changed_nodes":len(old[2]["changed"]),
        "identical_state_trace_and_reference":True,
        "prior_prepare_ms":round(old[0],3),"new_prepare_ms":round(new[0],3),
        "timing":measurements,
        "incremental_speedup":round(statistics.median(times["prior_incremental"])/statistics.median(times["new_incremental"]),3),
        "new_incremental_below_new_full":statistics.median(times["new_incremental"])<statistics.median(times["new_full"])}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("prior_engine",type=Path)
    ap.add_argument("--repetitions",type=int,default=15)
    args=ap.parse_args()
    prior=load_prior(args.prior_engine)
    cases=[run(prior,n,dense,args.repetitions) for n in (100,1000) for dense in (False,True)]
    return {"version":"0.1.1","prior_commit":"b65c05128d3693b411e16f100a2eff7412410a68",
            "python":sys.version.split()[0],"repetitions":args.repetitions,
            "cases":cases,
            "local_prediction_met":all(x["incremental_speedup"]>=2 and x["new_incremental_below_new_full"] for x in cases if not x["dense"]),
            "limits":["Warm in-process reuse; not a cold end-to-end pipeline or real manuscript benchmark.",
                      "Timing includes new snapshot digest but excludes output rendering and initial model parsing; graph and base preparation measured separately once.",
                      "Cache increases persistent memory; memory usage not measured.",
                      "Conventional caching only; no LLM, semantic fidelity or voice result."]}
if __name__=="__main__":print(json.dumps(main(),indent=2))
