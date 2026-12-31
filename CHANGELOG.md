# Changelog

## 0.1.2 — 2026-12-31
- Add exact finite-domain zero-residual solver with hard Boolean constraints and explicit editable domains.
- Add integer nonlinear interaction terms with signed coefficients, safe cost bounds, and explicit unresolved and incomplete statuses.
- Retain tied minima or enumerate all verified zeros; project selected propositions across them even with a capped stored solution set.
- Add synthetic command-line example, independent exhaustive tests and comparison benchmark.
- Worst-case exponential complexity and potential loss of correlations in marginal projections remain explicit research limitations.

## 0.1.1 — 2026-12-31
- Cache immutable graph topology, index, ranks and program/state digests.
- Emit local change trace directly and avoid full graph comparison in the incremental path.
- Preserve exact snapshot and trace output; 17 public regression methods pass.
- Compare prior/current versions at 400 and 4,000 rules, sparse and dense; localized warm predictions met. Dense changes still favor full evaluation.
- Add a writing workflow for code-assisted work and independent evaluation.

## 0.1.0 — initial public release, 2026-12-31
- Published executable DAG operations, alternatives, checked interventions,
  controlled reconstruction, and scoped text revision.
- Added reproducible public synthetic tests and benchmark.
- Preserved private book-specific data and historical Git commits separately;
  public Git history starts with this deliberately sanitized release.
- No automatic semantic extraction, independent model comparison or verified
  voice transformation is claimed.
