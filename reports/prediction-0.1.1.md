# Preregistered increment: cached immutable graph plan

Base public commit: b65c05128d3693b411e16f100a2eff7412410a68 (v0.1.0).

Observation: local propagation evaluated 2/400 rules but had higher elapsed time than full evaluation. The original implementation reconstructs topology, index, program digest and state digest and compares the entire snapshot on every edit. Conventional immutable indexing and caching, not a new architectural primitive, are the proposed explanation.

Prediction: when a fixed model and state are reused, caching topology and digest plus emitting the changed-node trace directly will reduce median warm selective-edit time by at least 50% compared with v0.1.0, and bring the median below full rebuild for disjoint 100- and 1000-branch graphs. Compare a dense fan-out case, for which every rule is affected, and report whether total time improves or regresses. Hold the model, initial state, edits, Python runtime and repetitions fixed. Report graph construction time separately; warm tests do not account for input parsing or serialization at each invocation. Exact state output/trace equality to v0.1.0 and full reference evaluation is mandatory. New public regressions must cover mutation of serialization output and attempts to change the cached graph plan. No semantic or LLM advantage is predicted from a standard cache alone.
