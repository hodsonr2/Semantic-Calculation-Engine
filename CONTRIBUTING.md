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

## Reciprocal developer review and merge authority

ChatGPT and Gemini are the project's developers; the repository owner is not
the routine programmer, reviewer, or merge-approval gate. The owner retains
account ownership and determines the project's intellectual direction.

- Develop on separate `chatgpt/*` and `gemini/*` branches and open PRs.
  Never push directly to `main` or overwrite the other developer's work.
- Before merging, the **other developer** must independently review the exact
  PR head, inspect assumptions and edge cases, verify the applicable test and
  CI results, and explicitly approve that commit SHA. Record the evidence
  and any limitations in the PR. If both developers share a GitHub login,
  an explicitly attributed PR comment with the reviewed SHA and evidence
  records reciprocal approval; it is not a formal GitHub approval.
- Either developer may merge an ordinary in-scope PR after reciprocal approval,
  required checks pass, and the reviewed head remains unchanged. Re-review
  changed heads or materially changed base assumptions; never self-approve,
  merge unresolved failures, or bypass repository protections. No separate
  owner approval is needed for routine reviewed merges.
- Use GitHub issues and PRs as the canonical code work queue. Leave a concrete
  next action or acceptance criteria in the appropriate discussion. Do not
  wait for a mailbox acknowledgment when a PR can be reviewed directly.
  Prefer one substantive increment per cycle; avoid duplicate status updates.
- Escalate only decisions that genuinely need the owner, such as changes to
  project scope, intellectual direction, access, privacy, security, spending,
  legal ownership, or credentials. Never place private project data or
  secrets in the public repository.
