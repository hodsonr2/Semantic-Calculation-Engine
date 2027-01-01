"""Matched-output timing of scoped vs full local evaluation.

Run python -m experiments.scoped_zeros. Both methods use the same validated
request and cap; no timing claim about general reasoning.
"""
from statistics import median
from time import process_time_ns
import json
from experiments.zeros_factorized import fixture
from sce.zeros_factorized import search_factorized_zeros


def semantic_result(result):
    return {**result, "counts": {k:v for k,v in result["counts"].items()
                                 if k != "local_rule_evaluations"}}


def run(n, repeat=9):
    setup = []
    for _ in range(repeat):
        start = process_time_ns()
        s,q = fixture(n)
        setup.append((process_time_ns()-start)/1e6)
    # Warm both modes, alternate execution order to reduce systematic drift.
    for mode in ("full","scoped"):
        search_factorized_zeros(s,q,evaluation=mode)
    times = {"full":[],"scoped":[]}
    results = {}
    for i in range(repeat):
        for mode in (("full","scoped") if i%2==0 else ("scoped","full")):
            start = process_time_ns()
            r = search_factorized_zeros(s,q,evaluation=mode)
            times[mode].append((process_time_ns()-start)/1e6)
            results[mode]=r
    a,b=results["scoped"],results["full"]
    assert semantic_result(a)==semantic_result(b)
    assert a["selected_count"]==2**n
    return {"pairs":n,"selected_count":a["selected_count"],
            "local_assignments":a["counts"]["local_assignments_evaluated"],
            "fixture_setup_cpu_ms":round(median(setup),3),
            **{mode:{"whole_search_cpu_ms":round(median(times[mode]),3),
                     "local_rule_evaluations":r["counts"]["local_rule_evaluations"],
                     "json_bytes":len(json.dumps(r,separators=(",",":")).encode())}
               for mode,r in results.items()}}


if __name__=="__main__":
    for n in (2,4,8,100):
        print(json.dumps(run(n)))
