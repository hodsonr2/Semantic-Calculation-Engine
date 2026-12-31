"""Tests for the connected-component factorized optimal-family solver (Issue #1)."""

from itertools import product
import unittest

from sce.factorized import (
    Constraint,
    CostTerm,
    FactorizedProblem,
    discover_components,
    make_binary_equality_pairs,
    solve_factorized,
)


def brute_force_optimal(problem: FactorizedProblem, tol: float = 1e-12):
    names = tuple(sorted(problem.variables.keys()))
    domains = [problem.variables[n] for n in names]
    best_cost = None
    count = 0
    for values in product(*domains):
        assign = dict(zip(names, values))
        if not all(c.predicate(assign) for c in problem.constraints):
            continue
        cost = sum(t.fn(assign) for t in problem.cost_terms)
        if best_cost is None or cost < best_cost - tol:
            best_cost = cost
            count = 1
        elif abs(cost - best_cost) <= tol:
            count += 1
    return best_cost, count


class TestFactorizedSolver(unittest.TestCase):
    def test_100_independent_binary_equality_pairs(self):
        problem = make_binary_equality_pairs(100)
        sol = solve_factorized(problem)

        self.assertTrue(sol.complete)
        self.assertFalse(sol.unsatisfiable)
        self.assertEqual(sol.component_count, 100)
        self.assertEqual(sol.total_optimal_count, 2**100)
        self.assertEqual(sol.min_cost, 0)
        # 100 factors x 2 optimal assignments each = 200 stored local assignments
        self.assertEqual(sol.representation_size, 200)
        # 100 factors x 4 local states explored each = 400 states total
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
        # Pair 0 and pair 1 merge into one component of 4 vars; 98 pairs remain separate.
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
        self.assertEqual(sol.min_cost, 0.0)
        # Merged factor has 3 optimal assignments {(0,0,0,0), (0,0,1,1), (1,1,0,0)}.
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
        bf_cost, bf_count = brute_force_optimal(problem)

        self.assertTrue(sol.complete)
        self.assertFalse(sol.unsatisfiable)
        self.assertEqual(sol.min_cost, bf_cost)
        self.assertEqual(sol.total_optimal_count, bf_count)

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
        # Merged component has 2^4 = 16 states; cap at 8 to force incomplete flag.
        sol = solve_factorized(coupled, max_states_per_component=8)

        self.assertFalse(sol.complete)
        self.assertFalse(sol.unsatisfiable)
        self.assertIsNone(sol.total_optimal_count)
        self.assertEqual(sol.component_count, 1)


if __name__ == "__main__":
    unittest.main()
