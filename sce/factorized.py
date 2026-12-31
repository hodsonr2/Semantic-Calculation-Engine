"""Connected-component factorized solver for unenumerated optimal solution families.

Implements an ordinary primal/interaction hypergraph baseline for Issue #1:
- Vertices are finite-domain variables with unique values per domain.
- Hyperedges are (a) hard constraints and (b) cost terms (including nonlinear
  cross-factor interactions).
- Scope-empty (global constant) constraints and cost terms are evaluated once
  globally rather than per connected component.
- Every declared scope is validated against variable keys, and callbacks
  receive only their declared scope projection to catch undeclared dependencies.
  Callbacks must be pure and deterministic.
- Exact global optimality uses tol=0.0 by default with finite numeric validation
  so local approximate ties cannot falsely compose across independent factors.
- Connected components yield an exact Cartesian-product factorization over
  independent subproblems.
- Optimal solution families are represented as a product of per-factor optimal
  assignment sets so counts like 2^100 are exact in O(k) without materializing
  the global assignment set.
- Explicitly reports unsatisfiability, incomplete search (when a coupled
  component exceeds max_states_per_component), states explored, and
  representation size.

This module is a standard baseline for measuring when graph decomposition
collapses counterfactual families and when nonlinear coupling destroys it.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import product
import math
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple, Union

Assignment = Dict[str, Any]
Numeric = Union[int, float, Fraction]


@dataclass(frozen=True)
class Constraint:
    """Hard constraint over a subset of variables (pure, deterministic predicate)."""

    name: str
    scope: Tuple[str, ...]
    predicate: Callable[[Assignment], bool]


@dataclass(frozen=True)
class CostTerm:
    """Additive objective term over a subset of variables (pure, deterministic)."""

    name: str
    scope: Tuple[str, ...]
    fn: Callable[[Assignment], Numeric]


@dataclass(frozen=True)
class FactorizedProblem:
    """Finite-domain optimization problem with explicit constraint/cost scopes."""

    variables: Dict[str, Tuple[Any, ...]]
    constraints: Tuple[Constraint, ...] = ()
    cost_terms: Tuple[CostTerm, ...] = ()


@dataclass(frozen=True)
class FactorSolution:
    """Exact (or marked incomplete) optimal solution family for one component."""

    variables: Tuple[str, ...]
    min_cost: Optional[Numeric]
    optimal_assignments: Tuple[Tuple[Any, ...], ...]
    states_explored: int
    complete: bool = True

    @property
    def optimal_count(self) -> int:
        return len(self.optimal_assignments)


@dataclass(frozen=True)
class FactorizedSolution:
    """Product-form representation of the global optimal solution family."""

    factors: Tuple[FactorSolution, ...]
    min_cost: Optional[Numeric]
    total_optimal_count: Optional[int]
    total_states_explored: int
    representation_size: int
    unsatisfiable: bool
    complete: bool
    elapsed_notes: str = ""

    @property
    def component_count(self) -> int:
        return len(self.factors)


class _UnionFind:
    def __init__(self, items: Iterable[str]) -> None:
        self.parent: Dict[str, str] = {x: x for x in items}

    def find(self, x: str) -> str:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if ra < rb:
                self.parent[rb] = ra
            else:
                self.parent[ra] = rb


def _validate_finite_cost(value: Any, term_name: str) -> Numeric:
    if isinstance(value, bool) or not isinstance(value, (int, float, Fraction)):
        raise ValueError(f"Cost term '{term_name}' returned non-numeric value: {value!r}")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"Cost term '{term_name}' returned non-finite cost: {value!r}")
    return value


def _project_assignment(assign: Assignment, scope: Tuple[str, ...]) -> Assignment:
    return {var: assign[var] for var in scope}


def validate_problem(problem: FactorizedProblem) -> None:
    """Validate domain uniqueness and declared constraint/cost scopes."""
    var_keys = set(problem.variables.keys())

    for var, domain in problem.variables.items():
        if len(domain) == 0:
            raise ValueError(f"Variable '{var}' has an empty domain.")
        # Check uniqueness without assuming all values are hashable.
        seen: List[Any] = []
        for val in domain:
            if any(val == existing and type(val) is type(existing) for existing in seen):
                raise ValueError(
                    f"Variable '{var}' domain contains duplicate value {val!r}."
                )
            seen.append(val)

    for constraint in problem.constraints:
        for var in constraint.scope:
            if var not in var_keys:
                raise ValueError(
                    f"Constraint '{constraint.name}' references unknown variable '{var}'."
                )

    for term in problem.cost_terms:
        for var in term.scope:
            if var not in var_keys:
                raise ValueError(
                    f"Cost term '{term.name}' references unknown variable '{var}'."
                )


def discover_components(problem: FactorizedProblem) -> List[Tuple[str, ...]]:
    """Return sorted connected components induced by constraints and cost terms."""
    validate_problem(problem)
    uf = _UnionFind(problem.variables.keys())

    for constraint in problem.constraints:
        if len(constraint.scope) > 1:
            first = constraint.scope[0]
            for var in constraint.scope[1:]:
                uf.union(first, var)

    for term in problem.cost_terms:
        if len(term.scope) > 1:
            first = term.scope[0]
            for var in term.scope[1:]:
                uf.union(first, var)

    groups: Dict[str, List[str]] = {}
    for var in problem.variables:
        root = uf.find(var)
        groups.setdefault(root, []).append(var)

    return [tuple(sorted(vars_)) for vars_ in sorted(groups.values(), key=lambda g: g[0])]


def _local_constraints_and_terms(
    problem: FactorizedProblem, comp_vars: Sequence[str]
) -> Tuple[List[Constraint], List[CostTerm]]:
    var_set = set(comp_vars)
    local_constraints = [
        c for c in problem.constraints if len(c.scope) > 0 and set(c.scope).issubset(var_set)
    ]
    local_terms = [
        t for t in problem.cost_terms if len(t.scope) > 0 and set(t.scope).issubset(var_set)
    ]
    return local_constraints, local_terms


def solve_factorized(
    problem: FactorizedProblem,
    *,
    max_states_per_component: int = 100_000,
    tol: float = 0.0,
) -> FactorizedSolution:
    """Solve each connected component independently and return product form.

    Args:
        problem: Finite-domain problem with validated scopes and unique domains.
        max_states_per_component: Must be a positive integer. Components whose
            Cartesian domain size exceeds this cap are marked incomplete.
        tol: Tie tolerance for local optimality. Defaults to 0.0 (exact equality)
            because local approximate ties do not compose into exact global
            optimal sets. Must be non-negative and finite.
    """
    if isinstance(max_states_per_component, bool) or max_states_per_component <= 0:
        raise ValueError(
            f"max_states_per_component must be a positive integer, got {max_states_per_component!r}."
        )
    if isinstance(tol, bool) or not isinstance(tol, (int, float)) or not math.isfinite(tol) or tol < 0.0:
        raise ValueError(f"tol must be a finite non-negative number, got {tol!r}.")

    validate_problem(problem)

    # Evaluate global scope-empty constraints and cost terms exactly once.
    global_constraints = [c for c in problem.constraints if len(c.scope) == 0]
    global_terms = [t for t in problem.cost_terms if len(t.scope) == 0]

    for constraint in global_constraints:
        if not constraint.predicate({}):
            return FactorizedSolution(
                factors=(),
                min_cost=None,
                total_optimal_count=0,
                total_states_explored=0,
                representation_size=0,
                unsatisfiable=True,
                complete=True,
            )

    global_cost: Numeric = 0
    for term in global_terms:
        global_cost = global_cost + _validate_finite_cost(term.fn({}), term.name)

    if not problem.variables:
        return FactorizedSolution(
            factors=(),
            min_cost=global_cost,
            total_optimal_count=1,
            total_states_explored=1,
            representation_size=0,
            unsatisfiable=False,
            complete=True,
        )

    components = discover_components(problem)
    factors: List[FactorSolution] = []
    total_states = 0
    repr_size = 0
    all_complete = True
    any_unsat = False

    for comp_vars in components:
        domains = [problem.variables[v] for v in comp_vars]
        space_size = math.prod(len(d) for d in domains)
        if space_size > max_states_per_component:
            all_complete = False
            factors.append(
                FactorSolution(
                    variables=comp_vars,
                    min_cost=None,
                    optimal_assignments=(),
                    states_explored=0,
                    complete=False,
                )
            )
            continue

        local_constraints, local_terms = _local_constraints_and_terms(problem, comp_vars)
        best_cost: Optional[Numeric] = None
        best_assignments: List[Tuple[Any, ...]] = []
        explored = 0

        for values in product(*domains):
            explored += 1
            assign = dict(zip(comp_vars, values))
            if not all(
                c.predicate(_project_assignment(assign, c.scope)) for c in local_constraints
            ):
                continue
            cost: Numeric = 0
            for t in local_terms:
                cost = cost + _validate_finite_cost(
                    t.fn(_project_assignment(assign, t.scope)), t.name
                )
            if best_cost is None:
                best_cost = cost
                best_assignments = [values]
            elif tol == 0.0:
                if cost < best_cost:
                    best_cost = cost
                    best_assignments = [values]
                elif cost == best_cost:
                    best_assignments.append(values)
            else:
                if cost < best_cost - tol:
                    best_cost = cost
                    best_assignments = [values]
                elif abs(cost - best_cost) <= tol:
                    best_assignments.append(values)

        total_states += explored
        repr_size += len(best_assignments)
        if best_cost is None:
            any_unsat = True

        factors.append(
            FactorSolution(
                variables=comp_vars,
                min_cost=best_cost,
                optimal_assignments=tuple(best_assignments),
                states_explored=explored,
                complete=True,
            )
        )

    if any_unsat:
        return FactorizedSolution(
            factors=tuple(factors),
            min_cost=None,
            total_optimal_count=0,
            total_states_explored=total_states,
            representation_size=repr_size,
            unsatisfiable=True,
            complete=all_complete,
        )

    if not all_complete:
        return FactorizedSolution(
            factors=tuple(factors),
            min_cost=None,
            total_optimal_count=None,
            total_states_explored=total_states,
            representation_size=repr_size,
            unsatisfiable=False,
            complete=False,
        )

    total_cost: Numeric = global_cost
    for f in factors:
        if f.min_cost is not None:
            total_cost = total_cost + f.min_cost
    total_count = math.prod(f.optimal_count for f in factors)

    return FactorizedSolution(
        factors=tuple(factors),
        min_cost=total_cost,
        total_optimal_count=total_count,
        total_states_explored=total_states,
        representation_size=repr_size,
        unsatisfiable=False,
        complete=True,
    )


def make_binary_equality_pairs(n_pairs: int) -> FactorizedProblem:
    """Build n_pairs independent binary equality pairs (x_i == y_i) with equal costs."""
    variables: Dict[str, Tuple[Any, ...]] = {}
    constraints: List[Constraint] = []
    for i in range(n_pairs):
        xi = f"x_{i:03d}"
        yi = f"y_{i:03d}"
        variables[xi] = (0, 1)
        variables[yi] = (0, 1)
        constraints.append(
            Constraint(
                name=f"eq_{i:03d}",
                scope=(xi, yi),
                predicate=lambda a, x=xi, y=yi: a[x] == a[y],
            )
        )
    return FactorizedProblem(variables=variables, constraints=tuple(constraints))
