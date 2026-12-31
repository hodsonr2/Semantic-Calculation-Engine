# Preregistered increment: exact zero-residual counterfactual search

Base: a8541abdb49e4589a046ae2cb89b89af96a2dbff, v0.1.1.
Define a zero as a state in which every explicitly declared constraint is known
and equals its required Boolean value. An unresolved constraint is not a zero.
Input domains are explicitly authorized; other inputs (including unknowns) are
fixed. Search for all verified zero states or all globally minimum-score zero
states using nonnegative per-input edit costs and optional signed nonlinear
monomials of edit indicators. Never generate missing facts as established truth.

Predictions:
- Exact search matches independent exhaustive enumeration on small finite domains,
  including ties, impossible constraints, explicit unknowns, and signed nonlinear
  terms. A bounded incomplete search must not claim optimality or infeasibility.
- On a synthetic chain of 12 Boolean variables constrained to agree, with the
  first variable forced to flip, partial-information pruning finds the same
  unique verified zero as exhaustive search while evaluating fewer than 10% as
  many candidate/partial states (2,048 complete assignments in the baseline).
  Compare wall time, not only counts; retain unfavorable outcomes.
- A signed interaction term can prefer a coordinated multi-input change over a
  single change while the hard constraints remain fixed. Independently calculate
  the score and confirm the result; this is mathematical optimization, not
  inherent semantic understanding.

Competing explanation: ordinary finite-domain constraint search with admissible
branch-and-bound and Strong Kleene partial evaluation suffices. No Riemann
hypothesis relationship or distinct architectural effect is asserted. Semantic
primes/constraints and costs must be specified or independently extracted and
reviewed; the search cannot establish source fidelity or literary quality.
