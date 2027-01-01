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

## Declarative factorized adapter (bounded, exact)

`sce.zeros_factorized.search_factorized_zeros(state, request, max_states_per_component=100_000)`
uses the same validated declarative domain, hard-constraint, integer-score and
snapshot contract, but a **different budget and result contract**. Transitive
editable ancestors of hard constraints and declared nonlinear score terms are
hyperedges; independently editable variables remain separate. This is
conservative structural decomposition, not a claim of maximally decomposing
all equivalent Boolean formulas. Projection does not induce a hard edge.
Projections contained in one factor (or fixed constants) are supported; a
cross-factor projection is rejected explicitly, not inferred from marginals.

Each component enumerates its complete local domain, retaining known-satisfied
assignments and counting unresolved assignments (no definite violation).
A scope-empty constraint is a constant gate evaluated against the consistent
base state. If local counts are `z_i` verified, `u_i` unresolved, then

```
Z = product(z_i)
U = product(z_i + u_i) - Z
```

Include the gate as a zero-variable factor, (1,0) for true, (0,1) for unknown,
(0,0) for a definite violation. Thus no verified zeros is not necessarily
infeasibility. Factors retain **all** selected local rows; global selected
family is their Cartesian product only if `verified_product_valid` is true.
For minimum cost, local exact integer minima sum and local ties multiply; for
all, every verified row stays. `verified_count` and `unresolved_count` count
complete leaves, NOT the pruned baseline's visited-leaf counters.
`max_solutions` caps materialized global examples only, not factor rows.
Sampled examples use the same revision-bound transaction and candidate hash
as the original solver; the factor rows preserve joint assignments within
each factor. Single-node projections are still marginals.

An oversized component yields `incomplete_search` and no global claims or
partial family. This bound is per-component domain size, not global evaluation
budget; explicit `max_evaluations` and other unsupported input keys fail closed.
The existing `zeros` API remains unchanged. By default, each local row
evaluates only editable-dependent rule ancestors of that factor's hard
constraints and projections, in topological order. Fixed ancestors use the
validated **current** snapshot, including earlier interventions; a fresh
overlay is used per row. Unrequested descendants (including cross-factor
expressions) are not evaluated. This partial view is not a complete State:
materialized global examples still use full evaluation and transaction checks.
The keyword `evaluation="full"` on the Python factorized API retains the
previous local evaluation path for matched comparisons. The per-row evaluation
count excludes setup, scope discovery, example validation and transaction
overhead; it is an actual count of locally evaluated rules, not total cost.
Both modes preserve exactly the same diagnostics, rows, projection and
transactions aside from this work counter. The CLI uses the scoped default.
This is query-scoped evaluation, not inter-update incremental caching.
Storage may grow with the largest local factor; no universal speedup claimed.
The result is a product representation, not evidence that the input semantic
constraints are true or complete.

For a matched output benchmark run `python -m experiments.scoped_zeros`.
Both modes use the same cap of one materialized example and the same
representation. The equality-pair fixture evaluates 4 assignments per pair
and 5 local rules per assignment in scoped mode, versus all 5n rules in full
mode. At 100 pairs, both represent 2^100 valid assignments via 200 local rows:
2,000 vs 200,000 local rule evaluations. Whole-search CPU includes validation,
plan construction, local scoring and example checking; fixture setup is timed
separately. Benchmark JSON differs only by the work counter. The example is
synthetic and structurally separable, not evidence of general reasoning gains.

CLI example using the existing synthetic fixture, explicitly replacing its
pruned evaluation budget with the component bound:

```sh
python -m sce evaluate fixtures/estate.json > /tmp/sce-estate-snapshot.json
python -c 'import json; d=json.load(open("fixtures/estate-zero-request.json")); d.pop("max_evaluations"); print(json.dumps(d))' > /tmp/sce-factor-request.json
python -m sce zeros-factorized fixtures/estate.json /tmp/sce-estate-snapshot.json /tmp/sce-factor-request.json --max-states-per-component 100
python -m unittest discover -s tests -v
```
