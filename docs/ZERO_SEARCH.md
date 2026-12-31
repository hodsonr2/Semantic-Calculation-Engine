# Semantic zero search

This is a conventional, finite constraint-optimization experiment inspired by a
semantic analogy, not a numerical Riemann-zero computation.

Given a base scenario `s0`, explicitly permitted alternative values `D_i` for
selected input variables, and hard constraints `C_j(s)=required_j`, define
residual as the ordered pair (number of known violations, number unresolved).
A **verified zero** has residual (0,0). No special relationship with the Riemann
zeta function is asserted. Declared prime constraints are candidates; the engine
does not discover whether they are linguistically complete or mathematically
irreducible.

For a candidate scenario let `d_i=1` when input i changes from the base,
and zero otherwise. The default objective is Hamming edit count. The generalized
score is an integer polynomial:

```
score(s) = sum_i w_i d_i + sum_T q_T product_{i in T} d_i
```

Here w_i is a nonnegative integer and q_T is a signed integer coefficient on a
declared interaction of two or more distinct editable inputs. A positive q_T
penalizes simultaneous changes; a negative one can favor a coupled change.
Signed scores are not a metric and do not establish semantic value. A domain
or score must be explicitly supplied and reviewed; no arbitrary function code
is evaluated from a request.

## Algorithm and evidence

Assign editable inputs over their authorized domains, using None as an unknown
while a variable is temporarily unassigned. Strong Kleene evaluation is
monotone in the information ordering: a known violated Boolean constraint
cannot be repaired merely by supplying values for its unknown inputs if the
partial result is already definite. Prune its subtree. For min-score search,
sum lower bounds for each objective term over the partially assigned inputs;
even when terms overlap, the sum is an admissible lower bound. Prune when
strictly worse than an already verified score (not equal, because all ties
must remain). Validate retained transactions against the program.

An explicit evaluation budget prevents an incomplete search from claiming
optimality or infeasibility. A stored-solution limit does not stop the search.
If a leaf has unresolved constraints it is not a verified zero. None in an
authorized domain is an unresolved input, not permission to invent a fact.

Optional projection records all observed values for requested nodes across
the entire selected set, even when only a few solutions are retained. A
known invariant is certified only on completion, on a nonempty set, with one
known Boolean value. This existential/unary projection **loses joint
correlations**; it is not yet a lossless representation of all configurations.
For a min-cost search the projection applies to all minimum-cost verified
zeros; for 'all' it covers all verified zeros.

## Reproduce

```sh
python -m sce evaluate fixtures/estate.json > snapshot.json
python -m sce zeros fixtures/estate.json snapshot.json fixtures/estate-zero-request.json
python experiments/zero_search.py
python -m unittest discover -s tests -v
```

The estate fixture searches for explicitly permitted changes needed to clear
transfer blockers under the existing modeled conditions. It finds an executable
transaction, not an independently verified story.

## Scalability

Worst-case finite-domain search is exponential. The equality-chain benchmark
has favorable propagation; a specialized conventional equality algorithm is
better still. This exact implementation should remain a reference on bounded
cases, not become the sole computation mechanism for all narrative representations.

Build the next stage around structural factorization and variable elimination:
identify disconnected constraint components, including nonlinear objective
couplings. For independent components the global zero set is a Cartesian product,
so counts multiply and additive component minima sum without expanding every
configuration; coupled components require joint handling. A 100-independent-pair
test with 2^100 solutions would distinguish a true factorized representation from
global enumeration. Verify small coupled and uncoupled cases against the exact
solver and conventional SAT/constraint/decision-diagram alternatives. Preserve
correlations and source evidence across the collapse.
