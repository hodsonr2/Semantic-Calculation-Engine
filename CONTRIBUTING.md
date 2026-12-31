# Contributing to the Semantic Calculation Engine

This repository is an evolving research instrument. Contributions should create
or improve an actual executable capability, or challenge a claimed capability
through a runnable test.

## Development and verification

- Work from the latest verified base commit. Use a branch or fork and submit a PR
  rather than directly overwriting work by another participant.
- State the hypothesis, prediction, strongest competing explanation, exact inputs,
  baseline and success/failure criteria before implementing the change.
- Add or preserve tests; never modify an expected result solely to pass a test.
- Run `python -m unittest discover -s tests -v` and the relevant benchmark.
- Report failures, null results, measured cost and uncertainty, not just successes.
- Keep separate observations, interpretations, hypotheses and findings. A
  source-anchored relationship is not automatically established; predictions and
  proposals are not executed experiments.
- Keep all public examples synthetic or explicitly cleared for public release.
  Never copy any private manuscript, book-specific data, protected conversation
  or credential into a commit, issue, PR, or public workflow log.

A useful PR includes the base commit, changed files, test command and actual
results, comparison with prior code and a conventional alternative, remaining
limitations, and suggested next increment.

Maintainer review should check independent evidence, regression results, data
protection and reproducibility before merging. Do not conflate model agreement
with correctness. Do not claim a distinct architectural primitive unless it
produces a discriminating measurable prediction.
