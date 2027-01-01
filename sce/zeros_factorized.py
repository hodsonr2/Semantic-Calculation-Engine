"""Exact product families for declarative SCE zero requests (bounded components).

Structural scopes are conservative transitive editable ancestors, not inferred
semantic independence. The generic factorized solver's component discovery is
shared; its binary predicate optimization cannot classify UNKNOWN leaves, so
this adapter explicitly enumerates ternary outcomes per component.
"""
from collections import ChainMap
from itertools import product, islice
from math import prod
from .engine import State, evaluate, intervene, require, digest, logic
from .factorized import Constraint, CostTerm, FactorizedProblem, discover_components
from .zeros import _prepare_zero_request, _bit


def editable_support(program, editable):
    """All editable ancestors; no structural edge inferred from projections."""
    editable = set(editable)
    require(editable <= program.fact_ids, "editable support outside facts")
    support = {}
    for i in program.topology()[0]:
        if i in program.fact_ids:
            support[i] = frozenset({i} if i in editable else ())
        else:
            support[i] = frozenset().union(*(support[a] for a in program.rule_index[i].args))
    return support


def _local_rule_plan(program, support, group, targets):
    """Demanded editable-dependent rule ancestors, in topological order.

    Fixed ancestors are already validated in state.values. Unrequested
    descendants (including cross-factor expressions) need not be evaluated.
    """
    rules = program.rule_index
    needed = set()
    pending = list(targets)
    while pending:
        i = pending.pop()
        require(support[i] <= group, "local evaluation scope mismatch")
        if not support[i] or i not in rules or i in needed:
            continue
        needed.add(i)
        pending.extend(rules[i].args)
    return tuple(rules[i] for i in sorted(needed, key=program.ranks.__getitem__))


def _local_values(base_values, assignment, plan):
    # Never reuse the mutable overlay between rows. Base values are read-only.
    # This is a partial view, NOT a complete consistent State or transaction.
    values = ChainMap(dict(assignment), base_values)
    for r in plan:
        values[r.id] = logic(r.op, [values[a] for a in r.args])
    return values


def search_factorized_zeros(state: State, request: dict, *, max_states_per_component=100_000,
                            evaluation="scoped"):
    """Return exact local selected rows + counts; distinct from pruned search API.

    Reject explicit max_evaluations and projections spanning components rather
    than translate mismatched budgets or invent joint correlations. No global
    proof or partial family is returned if a component exceeds its own cap.
    The default scoped local evaluator computes only demanded editable
    ancestors; evaluation="full" retains the previous reference path. Both
    paths fully validate materialized examples.
    """
    allowed = {"expected_state_sha256", "domains", "constraints", "project",
               "objective", "weights", "interactions", "max_solutions"}
    require(isinstance(request, dict) and set(request) <= allowed,
            "unsupported factorized request field (including max_evaluations)")
    require(type(max_states_per_component) is int and max_states_per_component > 0,
            "invalid component budget")
    require(evaluation in ("scoped", "full"), "invalid local evaluation mode")
    domains, constraints, projected, objective, weights, terms, _, cap, baseline = _prepare_zero_request(state, request)
    support = editable_support(state.program, domains)

    def evaluate_assignment(chosen):
        return evaluate(state.program, {**baseline, **chosen}, kind="counterfactual",
                        interventions=state.interventions)[0]

    # Real declared Boolean predicates and signed cost functions, used only for
    # structural discovery here; the ternary pass below distinguishes unknown.
    edges = tuple(Constraint(i, tuple(sorted(support[i])),
                             lambda a, i=i, target=target: evaluate_assignment(a).values[i] is target)
                  for i, target in constraints.items())
    interactions = tuple(CostTerm(str(ids), ids,
                                  lambda a, ids=ids, c=c: c * int(all(_bit(a[i], baseline[i]) for i in ids)))
                         for ids, c in terms)
    components = discover_components(FactorizedProblem(domains, edges, interactions))
    groups = [frozenset(c) for c in components]
    require(all(not support[i] or any(support[i] <= g for g in groups) for i in projected),
            "projection spans independent factors: unsupported; use search_zeros")
    sizes = [prod(len(domains[i]) for i in c) for c in components]
    counts = {"local_assignments_evaluated": 0, "global_cartesian_size": prod(sizes),
              "representation_rows": 0, "local_rule_evaluations": 0}
    result = {"expected_state_sha256": state.sha256, "objective": objective,
              "components": [list(c) for c in components],
              "constraint_support": {i: sorted(support[i]) for i in constraints},
              "counts": counts, "factors": [], "solutions": [], "projection": {},
              "verified_count": None, "unresolved_count": None,
              "selected_count": None, "minimum_score_seen": None,
              "selected_count_complete": False, "search_exhausted": False,
              "optimality_proven": False, "solutions_truncated": False,
              "status": "incomplete_search", "verified_product_valid": False}
    if any(n > max_states_per_component for n in sizes):
        return result

    def classification(values, req):
        if any(values[i] is not None and values[i] is not target for i, target in req.items()):
            return False
        if any(values[i] is None for i in req):
            return None
        return True

    constant = classification(state.values, {i: v for i, v in constraints.items() if not support[i]})
    z, admissible = int(constant is True), int(constant is not False)
    local_minima = []
    options = {i: ({state.values[i]} if not support[i] else set()) for i in projected}
    for c, group in zip(components, groups):
        req = {i: v for i, v in constraints.items() if support[i] and support[i] <= group}
        local_project = [i for i in projected if support[i] and support[i] <= group]
        local_terms = [(ids, coef) for ids, coef in terms if set(ids) <= group]
        plan = _local_rule_plan(state.program, support, group, [*req, *local_project]) if evaluation == "scoped" else None
        known = unresolved = 0
        rows = []
        best = None
        for vals in product(*(domains[i] for i in c)):
            a = dict(zip(c, vals))
            if plan is None:
                values = evaluate_assignment(a).values
                rule_count = len(state.program.rules)
            else:
                values = _local_values(state.values, a, plan)
                rule_count = len(plan)
            counts["local_assignments_evaluated"] += 1
            counts["local_rule_evaluations"] += rule_count
            outcome = classification(values, req)
            if outcome is False:
                continue
            if outcome is None:
                unresolved += 1
                continue
            known += 1
            bits = {i: _bit(a[i], baseline[i]) for i in c}
            score = sum(weights[i] * bits[i] for i in c) + sum(
                coef * prod(bits[i] for i in ids) for ids, coef in local_terms)
            if best is None or score < best:
                best = score
                if objective == "minimum_cost":
                    rows.clear()
                    for i in local_project:
                        options[i].clear()
            if objective == "all" or score == best:
                rows.append(list(vals))
                for i in local_project:
                    options[i].add(values[i])
        z *= known
        admissible *= known + unresolved
        local_minima.append(best)
        result["factors"].append({"variables": list(c), "selected_assignments": rows,
                                  "verified_count": known, "unresolved_count": unresolved,
                                  "minimum_score": best})
        counts["representation_rows"] += len(rows)

    u = admissible - z
    selected = prod(len(f["selected_assignments"]) for f in result["factors"]) if z else 0
    best = sum(local_minima) if z else None
    result.update(status="verified_zeros" if z else "no_verified_zero_unresolved" if u else "infeasible_in_declared_domains",
                  verified_count=z, unresolved_count=u, selected_count=selected,
                  minimum_score_seen=best, selected_count_complete=True,
                  search_exhausted=True, optimality_proven=bool(z and objective=="minimum_cost"),
                  solutions_truncated=selected > cap)
    # Local rows stay diagnostically available, but are not a global verified
    # family when the constant gate or any component has no verified solution.
    result["verified_product_valid"] = bool(z)
    for i, opts in options.items():
        opts = opts if z else set()
        result["projection"][i] = {"observed_options": [v for v in (False, True, None) if v in opts],
                                   "known_invariant": bool(z and len(opts)==1 and None not in opts),
                                   "options_complete": True, "observed_variation": len(opts)>1}
    if z:
        # Only capped examples are materialized. itertools.product pools the
        # already stored local rows, not the exponentially large full product.
        fs = result["factors"]
        for choice in islice(product(*(f["selected_assignments"] for f in fs)), cap):
            a = {i: v for f, vals in zip(fs, choice) for i, v in zip(f["variables"], vals)}
            partial = evaluate_assignment(a)
            require(classification(partial.values, constraints) is True, "factorized candidate mismatch")
            bits = {i: _bit(v, baseline[i]) for i, v in a.items()}
            score = sum(weights[i] * bits[i] for i in a) + sum(
                coef * prod(bits[i] for i in ids) for ids, coef in terms)
            changes = [{"id": i, "old": baseline[i], "new": a[i]} for i in sorted(a) if bits[i]]
            tx = None
            candidate = state
            if changes:
                tx = {"id": "zero-"+digest({"base": state.sha256, "assignment": a})[:24],
                      "expected_state_sha256": state.sha256, "changes": changes}
                candidate, _ = intervene(state, tx)
                require(candidate.values == partial.values, "candidate transaction mismatch")
            result["solutions"].append({"assignment": a, "score": score, "transaction": tx,
                                        "candidate_sha256": candidate.sha256,
                                        "constraint_values": {i: partial.values[i] for i in constraints}})
    return result
