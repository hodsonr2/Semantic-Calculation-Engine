# Initial research backlog

## Active increment

- Implemented exact zero-residual search, signed nonlinear costs and unary projections (v0.1.2). Independent exhaustive controls pass; favorable synthetic chain prunes aggressively. The next goal is *factored* mathematical collapse: detect independent constraint components (including coupling from nonlinear interactions), count and optimize products without enumerating the global Cartesian product, and preserve joint dependencies. Preregister a 100-independent-pair case with 2^100 valid configurations; prove exact count through component products and compare small cases to the solver oracle. Add coupled controls to reject invalid factorization. Consider variable elimination, decision diagrams or standard SAT/SMT/constraint solvers using actual measured costs, not novel names.

- Completed initial topology/digest/index caching and direct change trace (v0.1.1); the preregistered warm localized performance target was met at 400/4,000 rules. Dense updates still favor complete evaluation. Next: measure memory overhead, cold serialization/loading and adaptive selection of full versus incremental evaluation; do not assume a fixed threshold generalizes.
- Test exact-label factorization against flat JSON and conventional compression,
  accounting for dictionary and metadata overhead. Compression ratio alone
  does not establish semantic fidelity.
- Extend controlled writing: independent claim extraction, mode-independent
  voice constraints, controlled transformations, blinded style evaluation, and
  token/compute-matched ordinary LLM and context-only baselines.

## Queued

- Compositional relations and safe namespaces; explicit mapping, collision,
  temporal scope and cross-project tests.
- Independent narrative entailment: negation, argument reversal, temporal and
  modal relations, incomplete evidence, counterfactual invariance.
- Alternative scenario comparison and expressive uncertainty. Current
  strong Kleene DAG rules have no cycle or correlated-unknown semantics.
- Worker replacement with externalized conditions; compare executable checks
  against decisions only and written conditions. Test deliberately corrupted
  synthetic shared evidence and common-source vs independent verification.
- Architectural hypotheses that produce predictions distinct from standard
  graph calculation, indexing, caching or software enforcement.

No automatic extraction, LLM baseline or prose-voice gain is established.
