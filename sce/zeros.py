"""Exact finite-domain search for declared zero-residual semantic constraints.

A 'zero' means every supplied hard constraint is known and satisfied in the
explicit model, not proof of natural-language meaning. An unassigned editable
input is temporarily unknown; fixed unknowns are never guessed. Strong Kleene
definite results remain definite under information refinement, so a partial
known violation can safely prune all completions. The score is an integer
polynomial in edit indicators, with a conservative termwise lower bound.
"""
from __future__ import annotations
from .engine import State, evaluate, intervene, require, valid_value, digest

def _bit(value, original):
    return int(value is not original)

def _score_bounds(bits, weights, terms):
    """Each bit is (minimum, maximum), in {0,1}. Safe despite overlaps."""
    lo = sum(weights[i] * bits[i][0] for i in weights)
    hi = sum(weights[i] * bits[i][1] for i in weights)
    for ids, coefficient in terms:
        lower_product = int(all(bits[i][0] for i in ids))
        upper_product = int(all(bits[i][1] for i in ids))
        if coefficient >= 0:
            lo += coefficient * lower_product
            hi += coefficient * upper_product
        else:
            lo += coefficient * upper_product
            hi += coefficient * lower_product
    return lo, hi

def _prepare_zero_request(state: State, request: dict):
    """Shared validation and baseline consistency check for zero solvers."""
    require(request.get("expected_state_sha256") == state.sha256, "stale or wrong state")
    domains_raw = request.get("domains")
    require(isinstance(domains_raw, dict), "domains must be an object")
    require(set(domains_raw) <= state.program.fact_ids, "domain refers to unknown or derived node")
    domains = {}
    for i, domain in domains_raw.items():
        require(isinstance(domain, list) and bool(domain), "empty or invalid domain")
        require(all(valid_value(x) for x in domain), "invalid domain value")
        require(len(domain) == len(set(domain)), "duplicate domain value")
        domains[i] = tuple(sorted(domain, key=lambda v: (_bit(v,state.values[i]), [False,True,None].index(v))))
    # Hard constraints are explicitly declared Boolean targets, not implicit facts.
    raw_constraints = request.get("constraints")
    require(isinstance(raw_constraints,list) and bool(raw_constraints), "missing hard constraints")
    constraints = {}
    for c in raw_constraints:
        i = c["id"]
        require(i in state.program.node_ids and i not in constraints, "unknown or duplicate constraint")
        require(type(c["value"]) is bool, "constraint must require known Boolean")
        constraints[i] = c["value"]
    projected = request.get("project",[])
    require(isinstance(projected,list) and len(set(projected))==len(projected), "invalid projection")
    require(set(projected)<=state.program.node_ids,"projection includes unknown node")
    objective = request.get("objective","minimum_cost")
    require(objective in {"minimum_cost","all"}, "invalid objective")
    provided_weights = request.get("weights",{})
    require(isinstance(provided_weights,dict) and set(provided_weights)<=set(domains), "weight outside mutable scope")
    weights = {i:provided_weights.get(i,1) for i in domains}
    require(all(type(w) is int and w>=0 for w in weights.values()), "invalid linear cost")
    terms = []
    seen = set()
    raw_terms=request.get("interactions",[])
    require(isinstance(raw_terms,list),"interactions must be a list")
    for term in raw_terms:
        ids = term["ids"]
        require(isinstance(ids,list) and len(ids)>=2 and len(set(ids))==len(ids), "invalid nonlinear term")
        require(set(ids)<=set(domains), "interaction outside mutable scope")
        key = tuple(sorted(ids))
        require(key not in seen, "duplicate interaction")
        w = term["coefficient"]
        require(type(w) is int, "noninteger interaction coefficient")
        terms.append((key,w))
        seen.add(key)
    budget = request.get("max_evaluations",100_000)
    cap = request.get("max_solutions",128)
    require(type(budget) is int and budget>0 and type(cap) is int and cap>0, "invalid search budget")
    baseline = {f.id:state.values[f.id] for f in state.program.facts}
    full,_ = evaluate(state.program,baseline,kind=state.kind,interventions=state.interventions)
    require(full.values==state.values, "inconsistent base snapshot")
    return domains, constraints, projected, objective, weights, terms, budget, cap, baseline

def search_zeros(state: State, request: dict):
    """Search explicitly permitted scenarios; return transactions, not source edits.

    'minimum_cost' retains all globally minimal verified zeros up to the result
    storage cap; 'all' counts all verified zeros. A finite evaluation budget
    bounds search; result status and proof flags distinguish incomplete work.
    Pruned counts count partial subtrees, not all skipped assignments.
    """
    domains, constraints, projected, objective, weights, terms, budget, cap, baseline = _prepare_zero_request(state, request)
    ids = sorted(domains)
    potential = {i:(min(_bit(v,baseline[i]) for v in domains[i]),
                    max(_bit(v,baseline[i]) for v in domains[i])) for i in ids}
    count = {"evaluated_states":0,"rule_evaluations":0,"constraint_pruned_subtrees":0,
             "cost_pruned_subtrees":0,"unresolved_leaves":0,"verified_zero_leaves_seen":0}
    solutions=[]
    observed_options={i:set() for i in projected}
    best=None
    selected_count=0
    stack=[(0,{})]
    complete=True
    while stack:
        if count["evaluated_states"]>=budget:
            complete=False
            break
        index,chosen=stack.pop()
        bits={i:((_bit(chosen[i],baseline[i]),)*2 if i in chosen else potential[i]) for i in ids}
        lower,upper=_score_bounds(bits,weights,terms)
        if objective=="minimum_cost" and best is not None and lower>best:
            count["cost_pruned_subtrees"]+=1
            continue
        inputs={**baseline,**{i:None for i in ids},**chosen}
        partial,rules=evaluate(state.program,inputs,kind="counterfactual",interventions=state.interventions)
        count["evaluated_states"]+=1
        count["rule_evaluations"]+=rules
        vals={i:partial.values[i] for i in constraints}
        if any(v is not None and v is not constraints[i] for i,v in vals.items()):
            count["constraint_pruned_subtrees"]+=1
            continue
        if index==len(ids):
            if any(v is None for v in vals.values()):
                count["unresolved_leaves"]+=1
                continue
            require(lower==upper, "internal score bound mismatch")
            score=lower
            count["verified_zero_leaves_seen"]+=1
            if best is None or score<best:
                best=score
                if objective=="minimum_cost":
                    solutions=[]
                    selected_count=0
                    observed_options={i:set() for i in projected}
            if objective=="all" or score==best:
                selected_count+=1
                for i in projected:
                    observed_options[i].add(partial.values[i])
                if len(solutions)<cap:
                    changes=[{"id":i,"old":baseline[i],"new":chosen[i]} for i in ids if chosen[i] is not baseline[i]]
                    tx=None
                    candidate=state
                    if changes:
                        tx={"id":"zero-"+digest({"base":state.sha256,"assignment":chosen})[:24],
                            "expected_state_sha256":state.sha256,"changes":changes}
                        candidate,_=intervene(state,tx)
                        require(candidate.values==partial.values,"candidate transaction mismatch")
                    solutions.append({"assignment":dict(chosen),"score":score,"constraint_values":vals,
                                      "transaction":tx,"candidate_sha256":candidate.sha256})
            continue
        i=ids[index]
        for v in reversed(domains[i]):
            stack.append((index+1,{**chosen,i:v}))
    if not complete:
        status="incomplete_search"
    elif best is not None:
        status="verified_zeros"
    elif count["unresolved_leaves"]:
        status="no_verified_zero_unresolved"
    else:
        status="infeasible_in_declared_domains"
    projection={}
    for i,opts in observed_options.items():
        options=[v for v in (False,True,None) if v in opts]
        projection[i]={"observed_options":options, "known_invariant":complete and selected_count>0 and len(opts)==1 and None not in opts,
                       "options_complete":complete,"observed_variation":len(opts)>1}
    return {"status":status,"objective":objective,"search_exhausted":complete,
            "optimality_proven":complete and best is not None and objective=="minimum_cost",
            "selected_count_complete":complete,"selected_count":selected_count,
            "minimum_score_seen":best,"solutions_truncated":selected_count>len(solutions),
            "solutions":solutions,"counts":count,"projection":projection,
            "limits":"All results are relative to explicit model, authorized input domains and stated scores. Unknown is not a verified zero. Pruned counts are subtrees; budget/stored result limits are explicit. Projection reports single-node possibilities and loses joint correlations. This is not source entailment or proof of literary quality."}
