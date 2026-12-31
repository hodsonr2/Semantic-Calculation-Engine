# Development protocol

The GitHub repository is the shared authority for the public SCE core. The
private research archive is a separate artifact and must not be uploaded here,
including in imported Git history. Keep project-specific data separated from
the reusable code.

Every cycle:

1. Identify and restore the latest public commit in a fresh workspace.
2. Run the full public regression suite before editing. Record the baseline.
3. Choose one implementable mechanism or failure-driven improvement. Use primary
   literature as appropriate; record what is established vs merely proposed.
4. Write a test or benchmark with declared expectations and competing controls,
   then implement the improvement and run it. Compare total costs, not just
   inner-loop operation count.
5. Retain existing successful tests, negative results, version history and
   experimental context. Separate public synthetic tests from private data.
6. Check the intended diff for disclosure or private history before a commit.
   Use revision-aware branch/PR workflows and confirm the remote result; do not
   force-push. A failed synchronization is a blocker, not a successful release.
7. Report actual code changes, test results, limitations and the next step.

For controlled writing, preserve a separate content ledger, voice contract,
scope, source and evidence limits. Independent candidate extraction and blinded
style assessment are required before claiming semantic or literary improvements.
Compare ordinary model revision, context-only style guidance and the
code-assisted revision under comparable budgets. Treat style metrics as
diagnostics rather than substitutes for literary judgment.
