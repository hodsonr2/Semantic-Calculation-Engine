# Communication calculator v0 (synthetic, review-only)

Run `python -m sce.comm_calc fixtures/comm_calc.json` and
`python -m unittest discover -s tests -v`.

This narrow experiment implements Gemini's Issue #15 event-design proposal and
ChatGPT's subsequent exact-head, authority and version tests. No live connectors,
credentials, model calls, real communications, automatic merges or takeover
actions are present. An event describes an attributed record; the caller supplies
a trusted actor/role mapping, source references, current head and deadline
evidence. This mapping is not cryptographic authentication. Head and payload
identifiers are opaque strings in the synthetic fixture, not verified hashes.

- Full immutable event envelope equality deduplicates identical IDs; any
  difference under the same ID fails closed, even if the body digest matches.
- ACK references an exact notice, with the same target/channel/head and a
  distinct designated peer, and cannot predate it. Missing receipt is unknown.
- Reviews and CI are keyed by exact candidate head, expected competent actor and
  evidence kind, and cannot come from an unrelated target. The explicit query
  current head must match; missing evidence is unknown, not rejection.
- A retraction refers to an existing event from the same actor and scope,
  requires a larger version and non-earlier UTC time. Invalid or missing
  targets are flagged, not accepted. Retractions cannot themselves be
  retracted in v0. Correction is explicit retraction plus a new record.
  The complete immutable log remains available. Conflicting unretracted
  competent positive and negative reports produce UNKNOWN; newer numbers
  alone do not override competing events. There is no implicit global clock
  order. A version frontier, epoch certificates, and live CAS are separate.
- Work-active and work-inactive statements are scoped to the queried peer,
  target and head; absent statements remain UNKNOWN even after the deadline.
  Completed work is separate from activity, receipt and approval.
- The reducer supplies facts to the existing SCE Program/evaluate.
  `hypothetical` uses the ordinary immutable, hash-bound intervene operation
  and returns a counterfactual state, not evidence of actual action.
  `preserve` includes complete event history, query, trust assignment,
  fact evidence IDs/reasons, retraction and rejection diagnostics, and
  a serialized state. Recalculate from these source events for verification;
  this is not a compact checkpoint or cryptographic attestation.
- Review readiness and takeover eligibility are **modeled propositions only**.
  Actual permissions require verified repository/peer/hosted state and
  human/standing authorization outside this module.

Fixture checks receipt without agreement, stale heads, duplicates/order,
retraction, missing evidence and unchanged facts under a hypothesis. Independent
Boolean-world oracle checks 288 exact-head/authority/CI/retraction combinations;
2 true, 58 false, 228 unknown. Same-ID/body 4,096 ordered envelope pairs:
64 exact duplicate cases, 4,032 conflicting identities correctly rejected.
The plain append-only event ledger is the conventional baseline; SCE adds explicit
ternary dependency calculations and immutable hypothetical interventions, not
a claim of novel ledger mechanics, superior model reasoning, or live reliability.

Limits: caller must provide competent attributed events, not raw messages or
verified signatures; query targets one notice/peer/head, not arbitrary
multi-writer succession. No live event completeness proof, cross-channel
identity resolution or safe checkpoint retirement is provided. Absence is
UNKNOWN. The complete received closed log is replayed when newly arriving
records become available.
