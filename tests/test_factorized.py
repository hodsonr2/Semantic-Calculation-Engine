"""Tests for the connected-component factorized optimal-family solver (Issue #1)."""

from fractions import Fraction
from itertools import product
import math
import random
import unittest

from sce.factorized import (
    Constraint,
    CostTerm,
    FactorizedProblem,
    discover_components,
    make_binary_equality_pairs,
    solve_factorized,
)


def brute_force_optimal(problem: FactorizedProblem):
    global_constraints = [c for c in problem.constraints if len(c.scope) == 0]
    global_terms = [t for t in problem.cost_terms if len(t.scope) == 0]
    if any(not c.predicate({}) for c in global_constraints):
        return None, set()
    global_cost = sum(
        (Fraction.from_float(t.fn({})) if isinstance(t.fn({}), float) else Fraction(t.fn({}))
         for t in global_terms),
        Fraction(0),
    )

    names = tuple(sorted(problem.variables.keys()))
    if not names:
        return global_cost, {()}

    domains = [problem.variables[n] for n in names]
    local_constraints = [c for c in problem.constraints if len(c.scope) > 0]
    local_terms = [t for t in problem.cost_terms if len(t.scope) > 0]

    best_cost = None
    best_worlds = set()
    for values in product(*domains):
        assign = dict(zip(names, values))
        if not all(c.predicate({v: assign[v] for v in c.scope}) for c in local_constraints):
            continue
        cost = global_cost
        for t in local_terms:
            val = t.fn({v: assign[v] for v in t.scope})
            cost += Fraction.from_float(val) if isinstance(val, float) else Fraction(val)
        if best_cost is None or cost < best_cost:
            best_cost = cost
            best_worlds = {values}
        elif cost == best_cost:
            best_worlds.add(values)
    return best_cost, best_worlds


def expand_product_worlds(sol, sorted_var_names):
    """Expand factorized optimal sets into global tuples (small instances only)."""
    index_by_var = {}
    for f_idx, f in enumerate(sol.factors):
        for v_idx, var in enumerate(f.variables):
            index_by_var[var] = (f_idx, v_idx)

    worlds = set()
    for combo in product(*(f.optimal_assignments for f in sol.factors)):
        world = tuple(combo[index_by_var[var][0]][index_by_var[var][1]] for var in sorted_var_names)
        worlds.add(world)
    return worlds


class TestFactorizedSolver(unittest.TestCase):
    def test_100_independent_binary_equality_pairs(self):
        problem = make_binary_equality_pairs(100)
        sol = solve_factorized(problem)

        self.assertTrue(sol.complete)
        self.assertFalse(sol.unsatisfiable)
        self.assertEqual(sol.component_count, 100)
        self.assertEqual(sol.total_optimal_count, 2**100)
        self.assertEqual(sol.min_cost, 0)
        self.assertEqual(sol.representation_size, 200)
        self.assertEqual(sol.total_states_explored, 400)

    def test_cross_factor_hard_constraint_merges_components(self):
        base = make_binary_equality_pairs(100)
        coupling = Constraint(
            name="couple_0_1",
            scope=("x_000", "x_001"),
            predicate=lambda a: a["x_000"] != a["x_001"],
        )
        problem = FactorizedProblem(
            variables=base.variables,
            constraints=base.constraints + (coupling,),
            cost_terms=base.cost_terms,
        )
        sol = solve_factorized(problem)

        self.assertTrue(sol.complete)
        self.assertFalse(sol.unsatisfiable)
        self.assertEqual(sol.component_count, 99)
        self.assertEqual(sol.total_optimal_count, 2**99)

    def test_cross_factor_nonlinear_cost_merges_components(self):
        base = make_binary_equality_pairs(100)
        nonlinear_term = CostTerm(
            name="nl_0_1",
            scope=("x_000", "x_001"),
            fn=lambda a: 5.0 * (a["x_000"] * a["x_001"]),
        )
        problem = FactorizedProblem(
            variables=base.variables,
            constraints=base.constraints,
            cost_terms=(nonlinear_term,),
        )
        sol = solve_factorized(problem)

        self.assertTrue(sol.complete)
        self.assertFalse(sol.unsatisfiable)
        self.assertEqual(sol.component_count, 99)
        self.assertEqual(sol.min_cost, 0)
        self.assertEqual(sol.total_optimal_count, 3 * (2**98))

    def test_small_case_matches_exhaustive_enumeration(self):
        variables = {f"v{i}": (0, 1) for i in range(4)}
        constraints = (
            Constraint("eq01", ("v0", "v1"), lambda a: a["v0"] == a["v1"]),
            Constraint("eq23", ("v2", "v3"), lambda a: a["v2"] == a["v3"]),
        )
        cost_terms = (
            CostTerm("nl12", ("v1", "v2"), lambda a: 2.0 * (a["v1"] * a["v2"])),
            CostTerm("lin0", ("v0",), lambda a: 1.0 * a["v0"]),
        )
        problem = FactorizedProblem(variables=variables, constraints=constraints, cost_terms=cost_terms)
        sol = solve_factorized(problem)
        bf_cost, bf_worlds = brute_force_optimal(problem)

        self.assertTrue(sol.complete)
        self.assertFalse(sol.unsatisfiable)
        self.assertEqual(sol.min_cost, bf_cost)
        self.assertEqual(sol.total_optimal_count, len(bf_worlds))
        self.assertEqual(expand_product_worlds(sol, sorted(variables.keys())), bf_worlds)

    def test_unsatisfiable_factor(self):
        problem = FactorizedProblem(
            variables={"x": (0, 1), "y": (0, 1)},
            constraints=(
                Constraint("c1", ("x",), lambda a: a["x"] == 0),
                Constraint("c2", ("x",), lambda a: a["x"] == 1),
            ),
        )
        sol = solve_factorized(problem)

        self.assertTrue(sol.unsatisfiable)
        self.assertEqual(sol.total_optimal_count, 0)
        self.assertIsNone(sol.min_cost)

    def test_incomplete_search_handling(self):
        problem = make_binary_equality_pairs(2)
        coupling = Constraint(
            name="couple_0_1",
            scope=("x_000", "x_001"),
            predicate=lambda a: a["x_000"] != a["x_001"],
        )
        coupled = FactorizedProblem(
            variables=problem.variables,
            constraints=problem.constraints + (coupling,),
        )
        sol = solve_factorized(coupled, max_states_per_component=8)

        self.assertFalse(sol.complete)
        self.assertFalse(sol.unsatisfiable)
        self.assertIsNone(sol.total_optimal_count)
        self.assertEqual(sol.component_count, 1)

    # --- Regression tests for ChatGPT PR #4 review counterexamples ---

    def test_empty_scope_constant_cost_counted_once(self):
        problem = FactorizedProblem(
            variables={"x": (0, 1), "y": (0, 1)},
            cost_terms=(CostTerm("k", (), lambda a: 7),),
        )
        sol = solve_factorized(problem)
        self.assertTrue(sol.complete)
        self.assertFalse(sol.unsatisfiable)
        self.assertEqual(sol.min_cost, 7)
        self.assertEqual(sol.total_optimal_count, 4)

    def test_empty_variables_global_false_constraint_unsat(self):
        problem = FactorizedProblem(
            variables={},
            constraints=(Constraint("false", (), lambda a: False),),
        )
        sol = solve_factorized(problem)
        self.assertTrue(sol.unsatisfiable)
        self.assertEqual(sol.total_optimal_count, 0)
        self.assertIsNone(sol.min_cost)

    def test_unknown_scope_variable_raises(self):
        problem = FactorizedProblem(
            variables={"x": (0, 1)},
            constraints=(Constraint("missing", ("z",), lambda a: a["z"] == 1),),
        )
        with self.assertRaises(ValueError):
            solve_factorized(problem)

    def test_duplicate_domain_values_raise(self):
        problem = FactorizedProblem(variables={"x": (0, 0, 1)})
        with self.assertRaises(ValueError):
            solve_factorized(problem)

    def test_exact_tie_semantics_rejects_false_local_tie_composition(self):
        problem = FactorizedProblem(
            variables={"x": (0, 1), "y": (0, 1)},
            cost_terms=(
                CostTerm("cx", ("x",), lambda a: 0.75e-12 * a["x"]),
                CostTerm("cy", ("y",), lambda a: 0.75e-12 * a["y"]),
            ),
        )
        sol = solve_factorized(problem)
        self.assertTrue(sol.complete)
        self.assertEqual(sol.min_cost, 0)
        self.assertEqual(sol.total_optimal_count, 1)

    def test_undeclared_scope_dependency_blocked_by_projection(self):
        problem = FactorizedProblem(
            variables={"x": (0, 1), "y": (0, 1)},
            constraints=(Constraint("sneaky", ("x",), lambda a: a["y"] == 1),),
        )
        with self.assertRaises(KeyError):
            solve_factorized(problem)

    def test_nonfinite_cost_and_invalid_caps_raise(self):
        nan_problem = FactorizedProblem(
            variables={"x": (0, 1)},
            cost_terms=(CostTerm("bad", ("x",), lambda a: math.nan),),
        )
        with self.assertRaises(ValueError):
            solve_factorized(nan_problem)

        valid = make_binary_equality_pairs(1)
        with self.assertRaises(ValueError):
            solve_factorized(valid, max_states_per_component=0)
        with self.assertRaises(ValueError):
            solve_factorized(valid, max_states_per_component=2.5)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            solve_factorized(valid, tol=-1.0)
        with self.assertRaises(ValueError):
            solve_factorized(valid, tol=1.0)

    def test_large_float_sum_no_overflow(self):
        problem = FactorizedProblem(
            variables={"x": (0,), "y": (0,)},
            cost_terms=(
                CostTerm("cx", ("x",), lambda a: 1e308),
                CostTerm("cy", ("y",), lambda a: 1e308),
            ),
        )
        sol = solve_factorized(problem)
        self.assertTrue(sol.complete)
        self.assertFalse(sol.unsatisfiable)
        self.assertEqual(sol.min_cost, Fraction.from_float(1e308) * 2)
        self.assertEqual(sol.total_optimal_count, 1)

    def test_float_precision_loss_prevented_by_exact_fraction(self):
        problem = FactorizedProblem(
            variables={"x": (0,), "y": (0, 1)},
            cost_terms=(
                CostTerm("cx", ("x",), lambda a: 1e20),
                CostTerm("cy", ("y",), lambda a: float(a["y"])),
            ),
        )
        sol = solve_factorized(problem)
        self.assertTrue(sol.complete)
        self.assertEqual(sol.total_optimal_count, 1)
        self.assertEqual(sol.min_cost, Fraction.from_float(1e20))

    def test_random_small_problems_full_world_set_equivalence(self):
        rng = random.Random(20261231)
        for _ in range(50):
            n_vars = rng.randint(2, 5)
            names = [f"v{i}" for i in range(n_vars)]
            variables = {n: tuple(range(rng.randint(2, 3))) for n in names}

            constraints = []
            for c_idx in range(rng.randint(0, 3)):
                scope = tuple(sorted(rng.sample(names, rng.randint(0, min(2, n_vars)))))
                allowed = {
                    vals for vals in product(*(variables[v] for v in scope)) if rng.random() > 0.3
                }
                constraints.append(
                    Constraint(
                        name=f"c{c_idx}",
                        scope=scope,
                        predicate=lambda a, s=scope, al=allowed: tuple(a[v] for v in s) in al,
                    )
                )

            cost_terms = []
            for t_idx in range(rng.randint(0, 3)):
                scope = tuple(sorted(rng.sample(names, rng.randint(0, min(2, n_vars)))))
                table = {
                    vals: rng.randint(-3, 3) for vals in product(*(variables[v] for v in scope))
                }
                cost_terms.append(
                    CostTerm(
                        name=f"t{t_idx}",
                        scope=scope,
                        fn=lambda a, s=scope, tb=table: tb[tuple(a[v] for v in s)],
                    )
                )

            problem = FactorizedProblem(
                variables=variables,
                constraints=tuple(constraints),
                cost_terms=tuple(cost_terms),
            )
            sol = solve_factorized(problem)
            bf_cost, bf_worlds = brute_force_optimal(problem)

            self.assertTrue(sol.complete)
            if bf_cost is None:
                self.assertTrue(sol.unsatisfiable)
                self.assertEqual(sol.total_optimal_count, 0)
            else:
                self.assertFalse(sol.unsatisfiable)
                self.assertEqual(sol.min_cost, bf_cost)
                self.assertEqual(sol.total_optimal_count, len(bf_worlds))
                self.assertEqual(expand_product_worlds(sol, sorted(names)), bf_worlds)


if __name__ == "__main__":
    unittest.main()
