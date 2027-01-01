# Experimental signed-relation synthesis

Run:

    python -m sce.synthesis fixtures/synthesis.json
    python -m unittest discover -s tests -v

The input represents two **separate, annotated worlds**. The caller declares
a one-to-one role correspondence, explicitly selected contrast pairs, authorized
analogy proposals and reasoned displacements. A relation has an ID, predicate,
operands, true/false/unknown value, witness and epistemic label. The source and
target inventories are immutable within the operation.

A contrast requires a shared participant, the same aligned condition true in
both worlds, and the same aligned property known to be opposite. SCE emits the
two counterexamples that refute the implications condition => property and
condition => not-property across the declared worlds. This is a bounded new
conclusion computed from two separate witnesses, not a universal generalization
or proof that the role alignment is justified.

Every ordered source relation receives one primary `outcome` from a closed
set: `retained`, `witnessed_contrast`, `partially_witnessed_contrast`,
`failed_contrast`, `unresolved_conflict`, `target_unknown`, `source_unknown`,
`unmapped`, `analogical_proposal`, or `declared_displacement`. A separate
`semantic_relation` reports the underlying alignment: `unmapped`,
`source_unknown`, `target_unknown`, `retained`, or `opposed` (in this
precedence order). It remains independent of requests, proposals, and
displacements; raw source/target values remain available. An analogy is a typed hypothesis with
target truth UNKNOWN: a known target contradiction is not overwritten. Target-only
relationships are separately reported, and failed contrast requests are visible.
Displacements are explicit and reviewable; a displacement request cannot mask
a known aligned contradiction. A known aligned agreement is flagged as
`displacement_agrees_with_target` rather than silently treated as absence.
Identifiers and role bindings with surrounding whitespace are rejected rather
than normalized; operands must be a list or tuple, not a scalar string.
Each contrast property's row includes ordered `contrast_requests` with separate
witnessed/failed statuses. A property with requests gets exactly one primary
status: all witnessed → `witnessed_contrast`; some witnessed →
`partially_witnessed_contrast`; none witnessed → `failed_contrast`.
Both partial and failed appear in the unresolved and review lists. This
takes precedence over clean-looking retention, opposition, unmapped or
UNKNOWN labels; the independent semantic relation and evidence remain visible.
Failure to witness is not evidence that the underlying property is false.
Rows without requests retain the previous outcome classifications.
Malformed contracts still raise an error rather than returning a plan.
Input request schema remains 1; output plan schema is now 2 because
the primary status contract changed. Consumers must recognize the new
status and reject/recompile schema-1 plans, not silently interpret them.
A hash-bound plan can be recompiled and compared
with its frozen inputs to reject tampering. No plan is marked semantically final.

The initial synthetic test exercises a shared delivery pattern with conflicting
motives: uniform delivery does not determine the fairness motive under the two
annotated protocol worlds. The program generates a controlled sentence expressing
this conclusion and a separate nondepletion analogy proposal. It produces
neither unrestricted prose nor independent judgment that the annotation is true.
The generic code deliberately has no project-specific literary data.

## Results at the preregistered base

- Existing baseline suite: 32 tests passed.
- With the new module: 43 tests passed (11 added).
- Independent exhaustive ternary oracle: 81 assignments; 2 positive
  contrasts, 79 no-contrast cases; all agreed.
- Eight serialized plan mutation controls rejected.
- Tests also reject disconnected contrast participants, alias collisions,
  missing rationale, stale inputs, invented target truth and known
  contradictory analogies; retain target-only records and unknowns.

Plain substitution, the trivial baseline, produces no classification,
non-entailment witness or conflict guard. A conventional signed relational
alignment and truth table can produce the same result; this is precisely the
implementation here, not evidence for a distinct reasoning architecture.

Scope: source annotations and role mappings remain human/model-authored;
shared participant checks do not establish relevance, causality or meaningful
analogy. The output is a computable planning constraint for a later writer and
independent checker. Arbitrary prose entailment, multi-role/multi-clause
correspondence, and autonomous creative realization remain open. A later
increment should use independently encoded unseen fixtures and a blinded
ordinary-prose comparator, check new text against the generated obligations,
and measure the cost/benefit of the entire workflow.
