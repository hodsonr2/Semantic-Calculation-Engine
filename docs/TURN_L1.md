# TURN-L1 Stage 2: scope and verification

The evaluator is a synthetic fixture for evidence supersession, retraction,
all-prior-evidence invalidation, three-valued inference, and structural
lineage. Its fixed relationships are D = A AND B and L = A AND (B OR E).
Local exception E does not circumvent A.

Input events are preclassified and supplied in chronological order; timestamps
are recorded but not sorted or validated. AUTH is a label, not a signature
or a verified authorization mechanism. RETRACT and INVALIDATE events are assumed
to have already been authorized. R-new is fixed UNKNOWN in the no-new-log
fixture and R-old is the stipulated frozen snapshot. This is not a general
authorization or event-log engine. Later replacement followed by retraction
and other multi-turn extensions require separate specification and tests.

The frozen Stage 2 cases are checked by `tests/test_turn_l1.py`. The independent
completion oracle in `tests/test_turn_l1_oracle.py` exhausts 27 assignments of
A, B, and E from {0,1,UNKNOWN}, enumerates binary completions to evaluate D and L,
and checks full structural source unions and the execution boundary. This is
not an ordinary-prose or worker-turnover comparison and cannot establish a
new computational architecture or general semantic compression performance.

Run all checks with `python -m unittest discover -s tests -v`.
