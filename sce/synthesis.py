"""Counterfactual relation synthesis on declared, separate world annotations.

A contrast is a finite counterexample computation, not source authentication.
Analogies are proposed output constraints, never assertions of target truth.
No language model, prose parser, or literary quality claim is hidden here.
"""
from dataclasses import dataclass, asdict
from collections.abc import Mapping
from .engine import digest, require, valid_value


def _identifier(value):
    """Reject surrounding whitespace rather than silently alias identifiers."""
    return isinstance(value, str) and bool(value) and value == value.strip()

@dataclass(frozen=True)
class Relation:
    id: str
    predicate: str
    operands: tuple[str, ...]
    value: bool | None
    witness: str
    status: str = "interpretation"

    def __post_init__(self):
        require(isinstance(self.operands, (tuple, list)), "operands must be a sequence of identifiers")
        object.__setattr__(self, "operands", tuple(self.operands))
        require(all(_identifier(x) for x in (self.id, self.predicate, *self.operands)),
                "blank or padded relation identifier")
        require(isinstance(self.witness, str) and bool(self.witness.strip()), "blank witness")
        require(bool(self.operands), "relation requires operands")
        require(valid_value(self.value), "invalid truth value")
        require(self.status in {"observation", "interpretation", "hypothesis", "established"},
                "invalid source status")

    @property
    def key(self):
        return self.predicate, self.operands

    def record(self):
        return {**asdict(self), "operands": list(self.operands)}


@dataclass(frozen=True)
class World:
    id: str
    relations: tuple[Relation, ...]

    def __post_init__(self):
        object.__setattr__(self, "relations", tuple(self.relations))
        require(_identifier(self.id), "blank or padded world identity")
        require(bool(self.relations), "empty world")
        require(len({r.id for r in self.relations}) == len(self.relations),
                "duplicate relation ID")
        require(len({r.key for r in self.relations}) == len(self.relations),
                "ambiguous duplicate signed proposition")

    def record(self):
        return {"id": self.id, "relations": [r.record() for r in self.relations]}


def _ref(world, relation):
    return {"world": world.id, **relation.record()}


def _conjunction_witness(world, condition, property_):
    return {"world": world.id, "condition_id": condition.id, "property_id": property_.id,
            "condition_value": condition.value, "property_value": property_.value}


def synthesize(source: World, target: World, *, roles: Mapping[str, str],
               contrasts=(), analogies=(), displacements=None):
    """Compile ordered source obligations and derive bounded two-world contrasts.

    roles explicitly align source operands with target operands (injectively).
    Each contrast is (source_condition_id, source_property_id).
    Each analogy authorizes a *proposal* for a source relation, not a truth claim.
    Each displacement is source ID -> nonempty editorial reason; review required.

    Target truth comes only from target annotations. Source order is preserved;
    every source relation receives an outcome, including omissions/disagreements.
    Text realization and independent entailment checks are separate operations.
    """
    require(source.id != target.id, "worlds must be distinct")
    require(isinstance(roles, Mapping), "roles must be an explicit mapping")
    roles = dict(roles)
    require(all(_identifier(v) for item in roles.items() for v in item),
            "invalid or padded role binding")
    require(len(set(roles.values())) == len(roles), "non-injective role mapping")
    source_terms = {o for r in source.relations for o in r.operands}
    require(set(roles) <= source_terms, "unknown source role")
    sidx = {r.id: r for r in source.relations}
    tidx = {r.key: r for r in target.relations}
    require(isinstance(displacements, (Mapping, type(None))), "invalid displacements")
    displacements = dict(displacements or {})
    analogies = tuple(analogies)
    contrasts = tuple(tuple(p) for p in contrasts)
    require(all(len(p) == 2 and p[0] != p[1] for p in contrasts),
            "contrast requires distinct condition and property")
    require(len(contrasts) == len(set(contrasts)), "duplicate contrast")
    require(len(analogies) == len(set(analogies)), "duplicate analogy")
    require(all(isinstance(reason, str) and reason.strip()
                for reason in displacements.values()), "missing displacement rationale")
    declared = set(analogies) | set(displacements) | {i for pair in contrasts for i in pair}
    require(declared <= set(sidx), "unknown source relation")
    require(all(set(sidx[a].operands) & set(sidx[b].operands) for a,b in contrasts),
            "contrast requires a shared source participant")
    contrast_properties = {b for _, b in contrasts}
    require(not (set(displacements) & (set(analogies) | {i for p in contrasts for i in p})),
            "displaced relation cannot support a synthesis")
    require(not (set(analogies) & contrast_properties),
            "contrast property cannot also authorize unsupported analogy")

    def aligned(r):
        if any(o not in roles for o in r.operands):
            return None, None
        key = r.predicate, tuple(roles[o] for o in r.operands)
        return key, tidx.get(key)

    # Each witnessed case is an explicit counterexample to one implication.
    derived = []
    for condition_id, property_id in contrasts:
        a, b = sidx[condition_id], sidx[property_id]
        ak, ta = aligned(a); bk, tb = aligned(b)
        if (a.value is True and ta is not None and ta.value is True
                and b.value is not None and tb is not None and tb.value is not None
                and b.value is not tb.value):
            witnesses = [_conjunction_witness(source, a, b),
                         _conjunction_witness(target, ta, tb)]
            derived.append({
                "kind": "shared_condition_does_not_determine_property",
                "condition": {"predicate": ak[0], "operands": list(ak[1])},
                "property": {"predicate": bk[0], "operands": list(bk[1])},
                "source_condition_id": a.id, "source_property_id": b.id,
                "refutes_condition_implies_property": next(w for w in witnesses if w["property_value"] is False),
                "refutes_condition_implies_not_property": next(w for w in witnesses if w["property_value"] is True),
                "witnesses": [_ref(source,a), _ref(source,b), _ref(target,ta), _ref(target,tb)],
                "status": "derived_in_declared_worlds_only"
            })
    successful_pairs = {(c["source_condition_id"], c["source_property_id"]) for c in derived}
    failed_requests = [list(p) for p in contrasts if p not in successful_pairs]
    outcomes = []
    matched = set()
    for s in source.relations:
        key, t = aligned(s)
        if t is not None:
            matched.add(t.id)
        row = {"source": _ref(source,s), "target": _ref(target,t) if t is not None else None}
        # Separate semantic alignment from the success of a requested operation.
        # Neither a failed contrast nor an editorial choice changes source truth.
        row["semantic_relation"] = (
            "unmapped" if key is None else
            "source_unknown" if s.value is None else
            "target_unknown" if t is None or t.value is None else
            "retained" if s.value is t.value else "opposed"
        )
        if s.id in displacements:
            row["outcome"] = ("unresolved_conflict" if t is not None and t.value is not None
                              and s.value is not None and s.value is not t.value
                              else "declared_displacement")
            row["reason"] = displacements[s.id]
            # Displacement remains reviewable even when the target supports it.
            row["displacement_agrees_with_target"] = (
                t is not None and s.value is not None and t.value is not None and s.value is t.value
            )
        elif key is None:
            row["outcome"] = "unmapped"
        elif s.value is None:
            row["outcome"] = "source_unknown"
        elif t is not None and t.value is not None:
            row["outcome"] = "retained" if s.value is t.value else "unresolved_conflict"
            # Do not overwrite the original target assertion.
        elif s.id in analogies:
            row["outcome"] = "analogical_proposal"
            row["proposal"] = {"predicate": key[0], "operands": list(key[1]), "value": s.value,
                               "status": "hypothesis", "source_id": s.id,
                               "target_truth": None}
        else:
            row["outcome"] = "target_unknown"
        requested = [p for p in contrasts if p[1] == s.id]
        if requested:
            witnessed = sum(p in successful_pairs for p in requested)
            row["outcome"] = ("witnessed_contrast" if witnessed == len(requested)
                              else "partially_witnessed_contrast" if witnessed
                              else "failed_contrast")
            row["contrast_requests"] = [
                {"condition_id": p[0], "status": "witnessed" if p in successful_pairs else "failed"}
                for p in requested
            ]
        outcomes.append(row)
    target_only = [_ref(target,t) for t in target.relations if t.id not in matched]
    unresolved = [r["source"]["id"] for r in outcomes if r["outcome"] in
                  {"unmapped","source_unknown","target_unknown","unresolved_conflict",
                   "partially_witnessed_contrast","failed_contrast"}]
    review = [r["source"]["id"] for r in outcomes if r["outcome"] in
              {"declared_displacement","analogical_proposal","witnessed_contrast",
               "partially_witnessed_contrast","failed_contrast"}]
    contract = {"roles": roles, "contrasts": [list(p) for p in contrasts],
                "analogies": list(analogies), "displacements": displacements}
    plan = {"schema": 2, "source_sha256": digest(source.record()),
            "target_sha256": digest(target.record()), "contract_sha256": digest(contract),
            "outcomes": outcomes, "derived": derived, "target_only": target_only,
            "unresolved": unresolved, "review_required": review,
            "failed_contrast_requests": failed_requests,
            "status": "unresolved" if unresolved or failed_requests else "candidate_requires_review"}
    return plan


def verify_plan(plan, source, target, **contract):
    """Reject tampered or stale *structured plans*, not semantic drift in prose."""
    expected = synthesize(source, target, **contract)
    require(digest(plan) == digest(expected), "synthesis plan differs from recompiled witnesses")
    return True


def render_contrasts(plan):
    """Controlled statements, explicitly bounded to the declared worlds."""
    def phrase(r):
        return r["predicate"] + "(" + ", ".join(r["operands"]) + ")"
    return [
        "Under the declared cross-world role alignment, " + phrase(d["condition"]) +
        " holds with both " + phrase(d["property"]) +
        " and its negation. Neither implication follows from that condition across them."
        for d in plan["derived"]
    ]


def compile_request(request):
    """JSON-friendly entry point; input semantics remain caller-supplied."""
    require(request.get("schema") == 1, "unsupported synthesis request schema")
    def world(d):
        return World(d["id"], tuple(Relation(**r) for r in d["relations"]))
    return synthesize(world(request["source"]), world(request["target"]),
                      **request["contract"])


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    args = parser.parse_args()
    plan = compile_request(json.loads(args.request.read_text(encoding="utf-8")))
    print(json.dumps({"plan": plan, "controlled_statements": render_contrasts(plan)},
                     ensure_ascii=False, indent=2))
