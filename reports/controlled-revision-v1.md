# Controlled relation audit v1

Base c42530cbefbbf189a426e0ef353038051e702fd4. Predictions before implementation:

* All eleven synthetic revisions below pass the existing scoped structural gate.
  Comparing ordered tuples extracted separately from both texts should catch
  every supported change of actor, target, time, modality, negation, order
  or multiplicity. Unsupported syntax on either side must block a match.
  A token multiset misses reversals, while exact text rejects passive equivalents.
  Active/passive form changes should be observable separately. No general
  meaning or literary voice claim. Two transfer examples use different verbs
  and names. They are fixed test cases, not a blinded independent sample.
* For 200 paragraphs and 50 single-paragraph changes, reusing parsed
  unchanged paragraphs should take less total elapsed time including setup
  than re-parsing both versions. Compare also with parsing the source once.
  Serialization and repeated full revision checks could dominate. No dense
  speed claim. Require identical audit output with and without reuse.
* Exact-label factoring should cost extra for short names and may save
  bytes on repeated long labels. Require exact round trip, include dictionary
  and compare zlib. No token saving assumed.
* In two synthetic organizations of eight fresh workers, replaying the same
  compromised source should fail together even with a quorum. With distinct
  source copies and at most two corruptions per organization a six-vote
  threshold should reject the wrong candidate. Repeating verification without
  any reference cannot restore missing evidence. This is a deterministic
  fault model, not evidence for independent intelligence.

## Reproduce

Run from the repository root with assertions enabled.

    python -m unittest discover -s tests -v
    python experiments/controlled_revision.py
    python experiments/benchmark.py

This additive experiment has its own version. No core release or change to
revision authorization. Example after constructing a scoped transaction:

    from sce.revision import revise
    from sce.controlled_revision import AuditPlan
    plan = AuditPlan(source)
    candidate, structural_report = revise(source, transaction)
    result = plan.check(candidate)

Use the same source plan for independent proposals against the same original.
Rebuild the plan when adopting a new source. The public synthetic fixture is
fixtures/controlled_revision.json. See controlled-revision-v1.json for measurements.

## Meaning of a result

Use only for a controlled-language ledger. Capitalized alphanumeric tokens
are literal entity IDs, even when spelled like pronouns. Sentences end in
periods. Optional time tags are Before noon, After noon and At dusk (with a
comma). Eight verbs support simple past or may/must, active or passive, with
optional negation. See the explicit verb table in sce/controlled_revision.py.
Whitespace is normalized. No interpretation of names, modal ambiguity, synonyms,
plurality, implicit time, causes or narrator attitudes. Sentence order matters
even where reordering would be harmless. Unsupported text anywhere in a
paragraph makes that paragraph unknown. A known change takes precedence in
the document summary. Inspect individual results for unresolved paragraphs.
Only match is a complete equality check for these rows. Grammatical form is
a separate per-paragraph set comparison, insensitive to rearrangements of
forms within a mixed paragraph. It does not grade voice. Use revise for
scope, version, protected phrases and claim metadata.

## Observations and controls

* Before editing 67 tests passed. Afterward 75 passed on Python 3.12.16 and
  3.13.5. The first test-first import failed before the module existed.
  Eleven structural passes yielded eight changed sequences, two equivalent
  passive rewrites and one unknown. The punctuation-stripped word multiset
  missed three changes. The separate post-implementation matrix checked 96
  active/passive pairs across four additional verbs, with no adjustments.
  These controlled fixtures share an author with the parser. The existing
  manuscript.json and revision-transaction.json also ran through revise and
  audit. Both ordinary paragraphs returned unknown, including the untouched
  paragraph. No automatic adoption, general prose coverage, blind literary
  test, LLM comparator or model-token savings demonstrated.
* Median wall time over nine rotated trials for 50 independent localized
  proposals against 200 paragraphs was 115.677 ms parsing both sides,
  73.992 ms parsing the original once and 53.218 ms also reusing unchanged
  rows. All serialized results were identical. Includes JSON input decoding,
  plan setup, scoped revisions, checks and report encoding. Excludes fixture
  creation, disk and process startup. All paths still scan every paragraph.
  Ordinary caching suffices. The unchanged DAG benchmark separately agreed
  with full evaluation (2 vs 400 rule evaluations). No DAG speedup attributed
  to this PR.
* The short-label prediction failed for raw JSON. Factoring 200 rows saved
  1,140 bytes even there, but lost 31 bytes after zlib. Long repeated labels
  saved 7,804 raw and 169 compressed bytes. Both factored round trips took
  longer. Timings include dictionary construction and exact row reconstruction,
  excluding parsing and zlib. Neither encoding beat the original raw text
  in raw bytes. The invariant is rows, not reproduction of original prose.
* Each of eight synthetic rounds checks a faithful and a reversed claim.
  Both groups must reach quorum separately. Each JSON pair counts accepted
  good and bad proposals independently. At 6/8, retained and replaced
  verifiers with correct evidence produced [8,0]. Dispersed errors yielded
  [8,0], synchronized errors [6,2] even at unanimity. Each verifier had
  two faulty references in both schedules. Unanimity blocked all dispersed
  proposals. With no reference, or equal-length irrelevant evidence even
  with twice the checks, no proposal passed. These are scripted extremes
  with no learning. Equal check counts do not imply equal CPU time. The
  single-run timings are diagnostic only. No distinctive architectural effect.

## Research connection and next falsifier

The separation of content, grammatical form and per-item outcomes is motivated
by [Values Drift](https://arxiv.org/abs/2612.49645) and
[Decision instability](https://arxiv.org/abs/2612.49782). Neither study
validates this grammar. Next compare separately authored natural prose with
a frozen relation ledger, recording coverage, false matches and abstentions
alongside a same-budget ordinary editor. Include unchanged plots with altered
justifications and keep style ratings blind to the intervention.
