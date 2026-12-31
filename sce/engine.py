"""A conventional acyclic dependency graph with explicit three-valued logic.

A value represents an explicitly modeled proposition, not a verified world fact.
Source labels and epistemic classifications are metadata; rules never upgrade them.
"""
from __future__ import annotations
from dataclasses import dataclass
from functools import cached_property
from types import MappingProxyType
from collections import defaultdict
from heapq import heappop, heappush
import hashlib
import json
from typing import Mapping

Value = bool | None
STATUS = {"observation", "interpretation", "hypothesis", "established"}
OPS = {"and", "or", "not", "copy"}

def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")

def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def valid_value(x):
    return x is None or type(x) is bool

@dataclass(frozen=True)
class Fact:
    id: str
    value: Value
    status: str
    source: str
    label: str

@dataclass(frozen=True)
class Rule:
    id: str
    op: str
    args: tuple[str, ...]
    label: str

    def __post_init__(self):
        object.__setattr__(self, "args", tuple(self.args))

@dataclass(frozen=True)
class Program:
    project: str
    facts: tuple[Fact, ...]
    rules: tuple[Rule, ...]

    def __post_init__(self):
        object.__setattr__(self, "facts", tuple(self.facts))
        object.__setattr__(self, "rules", tuple(self.rules))
        require(isinstance(self.project, str) and bool(self.project.strip()), "missing project")
        ids = [x.id for x in self.facts + self.rules]
        require(all(isinstance(i, str) and bool(i.strip()) for i in ids), "invalid id")
        id_set = set(ids)
        require(len(ids) == len(id_set), "duplicate id")
        for f in self.facts:
            require(valid_value(f.value), "invalid three-valued input")
            require(f.status in STATUS, "invalid epistemic status")
            require(isinstance(f.source, str) and bool(f.source.strip()), "fact requires source or explicit scenario")
        for r in self.rules:
            require(r.op in OPS, "unknown operator")
            require(all(a in id_set for a in r.args), "unresolved dependency")
            require(len(r.args) == len(set(r.args)), "duplicate dependency")
            require(len(r.args) == 1 if r.op in {"copy", "not"} else len(r.args) >= 2, "wrong operator arity")
        require(all(isinstance(n.label, str) and bool(n.label.strip()) for n in self.facts + self.rules), "missing proposition label")
        self.topology()  # rejects cycles before execution

    @classmethod
    def from_dict(cls, data):
        require(data.get("schema") == 1, "unsupported schema")
        return cls(data["project"], tuple(Fact(**f) for f in data["facts"]),
                   tuple(Rule(**{**r, "args": tuple(r["args"])}) for r in data["rules"]))

    def to_dict(self):
        return {"schema": 1, "project": self.project,
                "facts": [dict(vars(f)) for f in self.facts],
                "rules": [{**vars(r), "args": list(r.args)} for r in self.rules]}

    @cached_property
    def _topology(self):
        ids = [x.id for x in self.facts + self.rules]
        children = defaultdict(list)
        degree = dict.fromkeys(ids, 0)
        for r in self.rules:
            degree[r.id] = len(r.args)
            for parent in r.args:
                children[parent].append(r.id)
        queue = sorted(i for i in ids if degree[i] == 0)
        order = []
        while queue:
            node = heappop(queue)
            order.append(node)
            for child in children[node]:
                degree[child] -= 1
                if degree[child] == 0:
                    heappush(queue, child)
        require(len(order) == len(ids), "cyclic dependency; no cycle semantics defined")
        return tuple(order), MappingProxyType({i: tuple(sorted(children[i])) for i in ids})

    def topology(self):
        """Read-only, cached plan; immutable model makes reuse safe."""
        return self._topology

    @cached_property
    def rule_index(self):
        return MappingProxyType({r.id: r for r in self.rules})

    @cached_property
    def fact_ids(self):
        return frozenset(f.id for f in self.facts)

    @cached_property
    def node_ids(self):
        return self.fact_ids | frozenset(self.rule_index)

    @cached_property
    def ranks(self):
        return MappingProxyType({i: k for k,i in enumerate(self.topology()[0])})

    @cached_property
    def sha256(self):
        return digest(self.to_dict())

def logic(op, values):
    if op == "copy":
        return values[0]
    if op == "not":
        return None if values[0] is None else not values[0]
    if op == "and":
        return False if False in values else None if None in values else True
    if op == "or":
        return True if True in values else None if None in values else False
    raise ValueError("unknown operator")

@dataclass(frozen=True)
class State:
    program: Program
    values: Mapping[str, Value]
    kind: str = "base"
    interventions: tuple[str, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "values", MappingProxyType(dict(self.values)))
        object.__setattr__(self, "interventions", tuple(self.interventions))
        require(self.values.keys() == self.program.node_ids, "incomplete state")
        require(all(valid_value(v) for v in self.values.values()), "invalid state value")
        require(self.kind in {"base", "counterfactual"}, "invalid state kind")
        require(self.kind == "counterfactual" or not self.interventions, "base cannot contain interventions")
        require(len(self.interventions) == len(set(self.interventions)), "duplicate intervention")
        require(all(isinstance(i, str) and i.strip() for i in self.interventions), "invalid intervention ID")
        if self.kind == "base":
            require(all(self.values[f.id] is f.value for f in self.program.facts), "base input drift")

    def to_dict(self):
        return {"program_sha256": self.program.sha256, "kind": self.kind,
                "interventions": list(self.interventions), "values": dict(self.values)}

    @cached_property
    def sha256(self):
        return digest(self.to_dict())

    @classmethod
    def from_dict(cls, program, snapshot):
        require(snapshot["program_sha256"] == program.sha256, "wrong program")
        state = cls(program, snapshot["values"], snapshot["kind"], tuple(snapshot["interventions"]))
        full, _ = evaluate(program, {f.id: state.values[f.id] for f in program.facts},
                           kind=state.kind, interventions=state.interventions)
        require(full.values == state.values, "derived state mismatch")
        return state

def evaluate(program: Program, inputs=None, *, kind="base", interventions=()):
    values = {f.id: f.value for f in program.facts}
    if inputs is not None:
        require(set(inputs) == set(values), "input inventory mismatch")
        require(all(valid_value(v) for v in inputs.values()), "invalid input")
        values.update(inputs)
    rules = program.rule_index
    order, _ = program.topology()
    count = 0
    for i in order:
        if i in rules:
            r = rules[i]
            values[i] = logic(r.op, [values[a] for a in r.args])
            count += 1
    return State(program, values, kind, tuple(interventions)), count

def compare(before, after):
    require(before.program.sha256 == after.program.sha256, "different program")
    return {i: {"before": before.values[i], "after": after.values[i]}
            for i in sorted(before.values) if before.values[i] is not after.values[i]}

def intervene(state: State, transaction: dict):
    """Atomic, revision-bound, hypothetical input edit. Does not modify source facts.

    Recompute only directly affected rules, and propagate only when values change.
    Full recomputation is a separate baseline, not included in the measured work.
    """
    require(transaction["expected_state_sha256"] == state.sha256, "stale or wrong state")
    txid = transaction["id"]
    require(isinstance(txid, str) and bool(txid.strip()), "missing transaction ID")
    require(txid not in state.interventions, "duplicate intervention ID")
    facts = state.program.fact_ids
    changes = transaction["changes"]
    require(isinstance(changes, list) and bool(changes), "empty intervention")
    seen = set()
    for c in changes:
        i = c["id"]
        require(i in facts and i not in seen, "unknown, derived or duplicate input")
        require(valid_value(c["old"]) and valid_value(c["new"]), "invalid input")
        require(state.values[i] is c["old"], "old value mismatch")
        require(c["old"] is not c["new"], "no-op input edit")
        seen.add(i)
    values = dict(state.values)
    changed = {}
    for c in changes:
        values[c["id"]] = c["new"]
        changed[c["id"]] = {"before":c["old"], "after":c["new"]}
    rules = state.program.rule_index
    _, children = state.program.topology()
    rank = state.program.ranks
    pending = set()
    queue = []
    def schedule(i):
        for j in children[i]:
            if j not in pending:
                pending.add(j)
                heappush(queue, (rank[j], j))
    for i in seen:
        schedule(i)
    visited = []
    while queue:
        _, i = heappop(queue)
        pending.remove(i)
        r = rules[i]
        new = logic(r.op, [values[a] for a in r.args])
        visited.append(i)
        if new is not values[i]:
            changed[i] = {"before":values[i], "after":new}
            values[i] = new
            schedule(i)
    result = State(state.program, values, "counterfactual", state.interventions + (txid,))
    return result, {"evaluated_rules": visited, "changed": {i:changed[i] for i in sorted(changed)}}

def alternatives(branches):
    """Compare separate scenarios; never select one without evidence."""
    require(bool(branches), "no alternatives")
    states = list(branches.values())
    require(all(s.program.sha256 == states[0].program.sha256 for s in states), "different programs")
    result = {}
    for i in sorted(states[0].values):
        options = {name: s.values[i] for name,s in branches.items()}
        first = states[0].values[i]
        result[i] = {"invariant": all(v is first for v in options.values()),
                     "consensus_value": first if all(v is first for v in options.values()) else None,
                     "branches": options}
    return result

def reconstruct(state):
    """Controlled text, not free prose. Never labels counterfactual data as source truth."""
    descriptions = []
    for f in state.program.facts:
        value = state.values[f.id]
        changed = value is not f.value
        status = "counterfactual input" if changed else f.status
        descriptions.append({"id": f.id, "label": f.label, "value": value, "status": status, "source": f.source})
    for r in state.program.rules:
        descriptions.append({"id": r.id, "label": r.label, "value": state.values[r.id],
                             "status": "derived in explicit model", "dependencies": list(r.args), "operator": r.op})
    return descriptions
