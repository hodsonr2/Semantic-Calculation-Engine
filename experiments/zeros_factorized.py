"""Synthetic exact-family comparison; run python -m experiments.zeros_factorized."""
from statistics import median
from time import process_time_ns
import json
from sce.engine import Fact, Rule, Program, evaluate
from sce.zeros import search_zeros
from sce.zeros_factorized import search_factorized_zeros


def fixture(n):
    facts=[];rules=[];domains={};constraints=[]
    for i in range(n):
        a,b,na,nb,ab,nab,eq=(f"{p}{i:03}" for p in ("a","b","na","nb","ab","nab","eq"))
        for x in (a,b):
            facts.append(Fact(x,False,"hypothesis","synthetic",x))
            domains[x]=[False,True]
        for name,op,inputs in [(na,"not",(a,)),(nb,"not",(b,)),(ab,"and",(a,b)),(nab,"and",(na,nb)),(eq,"or",(ab,nab))]:
            rules.append(Rule(name,op,inputs,name))
        constraints.append({"id":eq,"value":True})
    state=evaluate(Program("synthetic_pairs",tuple(facts),tuple(rules)))[0]
    return state,{"expected_state_sha256":state.sha256,"domains":domains,
                  "constraints":constraints,"weights":dict.fromkeys(domains,0),"max_solutions":1}


def timed(fn, n=5):
    ts=[]
    for _ in range(n):
        t=process_time_ns();r=fn();ts.append((process_time_ns()-t)/1e6)
    return r,median(ts)


def main():
    for n in (2,4,6,8,100):
        state,req=fixture(n)
        f,ft=timed(lambda:search_factorized_zeros(state,req))
        assert f["selected_count"]==2**n
        row={"pairs":n,"exact_count":f["selected_count"],"factor_rows":f["counts"]["representation_rows"],
             "local_assignments":f["counts"]["local_assignments_evaluated"],"factor_cpu_ms":round(ft,3),
             "factor_json_bytes":len(json.dumps(f,separators=(",",":")).encode())}
        if n<=8:
            p,pt=timed(lambda:search_zeros(state,{**req,"max_solutions":2**n}))
            assert p["selected_count"]==f["selected_count"] and p["selected_count_complete"]
            row.update(plain_cpu_ms=round(pt,3),plain_states=p["counts"]["evaluated_states"],
                       full_plain_json_bytes=len(json.dumps(p,separators=(",",":")).encode()))
        print(json.dumps(row))


if __name__=="__main__":
    main()
