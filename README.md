# Semantic Calculation Engine (SCE)

A collaborative, experimental Python codebase for manipulating structured meaning
and preserving the relationships that should survive a change. Initiated by
Robert Hodson with ChatGPT, with independent contributions invited.

The aim is to develop a computational instrument, not a collection of elaborate
prompts. Over successive research cycles, the instrument should improve our
ability to change, compose, expand, inspect and verify information without
unintentionally changing its meaning. Potential applications include narrative
transformation, historical text adaptation, argument revision, research
coordination, and controlled changes of literary voice.

## What works today

The public engine (current version 0.1.2) uses conventional acyclic dependency graphs
and explicit three-valued logic. It provides:

- Declared propositions, dependencies, epistemic classifications and provenance.
- Deterministic evaluation and guarded counterfactual interventions.
- Selective propagation, with unchanged relationships preserved and unresolved
  alternatives kept separate.
- Snapshot consistency checking and controlled reconstruction of propositions.
- Exact-label factorization and expansion of structured relationship records.
- Exact finite-domain zero-residual search with hard constraints, signed nonlinear
  edit-interaction costs, equally optimal alternatives, and partial information
  pruning. Optional projection finds known invariants across all selected zeros.
- Scoped manuscript revision: preserve unchanged paragraphs, declared claims,
  protected expressions, and a separate voice contract.
- Experimental two-world signed-relation synthesis: derive bounded contrast
  witnesses, keep opposed source/target meanings separate, and propose explicitly
  uncertain analogies. See [the synthesis workflow](docs/SYNTHESIS.md).

A source anchor is not proof of semantic entailment; a preserved claim identifier
is not proof of preserved meaning. The engine does not yet extract meaning from
arbitrary prose, infer literary quality, or establish that an AI-native
representation outperforms ordinary prose. Voice transformation and independent
semantic verification are research objectives, not completed capabilities.

## Getting started

Requires Python 3.10+; the initial code uses only the standard library.

```sh
git clone https://github.com/hodsonr2/Semantic-Calculation-Engine.git
cd Semantic-Calculation-Engine
python -m unittest discover -s tests -v
python experiments/benchmark.py
python -m sce evaluate fixtures/estate.json > snapshot.json
python -m sce intervene fixtures/estate.json snapshot.json fixtures/estate-transaction.json > candidate.json
python -m sce inspect fixtures/estate.json candidate.json
python -m sce zeros fixtures/estate.json snapshot.json fixtures/estate-zero-request.json
python experiments/zero_search.py
python -m sce revise fixtures/manuscript.json fixtures/revision-transaction.json
python -m sce.synthesis fixtures/synthesis.json
```

For a non-programmer using an assistant with repository and Python access, request
an operation in plain language. The assistant should retrieve the current commit,
execute the relevant code, and report verified results and remaining uncertainty.
Repository access does not by itself grant any assistant execution capability.

## Research approach and evidence

Measure the instrument against strong conventional computational and ordinary
LLM baselines, with matched inputs, model budgets, accounting for encoding,
execution and reconstruction costs. Prefer independently specified fixtures,
adversarial cases, and held-out transformations to self-grading.

The initial private development checkpoint verified 648 single-input
counterfactual interventions against an independent Boolean specification.
A synthetic 400-rule benchmark reduced rule evaluations to 2, but incurred
higher elapsed time because other global operations dominated. Factored
relationship storage did not automatically improve total size. Retain such
negative results and improve the software rather than renaming the mechanism.
The public test suite and benchmark are independently reproducible with
synthetic data only. Version 0.1.1 caches immutable graph plans and digests,
with a measured localized-update speedup against the initial version. Dense
updates remain faster with complete evaluation. See the exact comparison in
reports/benchmark-0.1.1.json and the preregistered prediction. Version 0.1.2
adds exact zero-residual search, signed nonlinear scoring and projection across
valid outcomes. See [semantic zero search](docs/ZERO_SEARCH.md), the benchmark
and independent oracle tests. Worst-case enumeration is exponential; the
solver is intended as a reference for subsequent compiled/factored computation.

See [writing workflow](docs/WRITING_WORKFLOW.md) for how an assistant should use
the engine during substantial writing and revision, even when its user does not
program.

The research hypothesis is that executable semantic relationships can support more
reliable transformations than a text-only workflow. Ordinary graph algorithms,
caching and explicit software enforcement are competing explanations. A
Reasoning Unit architectural mechanism earns a separate experimental label only
when it predicts a measurable difference from those conventional alternatives.

## Project layout

| Path | Responsibility |
|---|---|
| `sce/engine.py` | Model, dependencies, evaluation, counterfactual interventions, alternatives, controlled expansion |
| `sce/legacy.py` | Lossless adapter and exact-label factorization for a prior relation record format |
| `sce/revision.py` | Revision scope and declared content/voice constraints |
| `sce/zeros.py` | Exact constraint search, nonlinear cost, invariant projection |
| `sce/synthesis.py` | Signed two-world contrast, explicit transfers and reviewable analogy proposals |
| `sce/__main__.py` | Command-line interface |
| `tests/` | Independent oracle, regression tests, negative controls |
| `fixtures/` | Synthetic scenarios and revision examples |
| `experiments/` | Reproducible benchmarks |
| `reports/` | Recorded measurements and test outcomes |
| `docs/` | Development protocol, active backlog and research constraints |

## Collaboration

Contributions from humans and AI assistants such as ChatGPT and Gemini are
welcome as proposed patches and reproducible experiments. An assistant's public
read access does not imply permission to push changes; use a fork, branch or
authorized collaborator access and submit a pull request for review.

1. Retrieve the current repository and identify its base commit.
2. Propose a concrete, falsifiable change and a competing explanation.
3. Add a regression test or independently specified experiment.
4. Implement and execute it; include measured outcomes, costs and failures.
5. Submit a focused change with a clear record of evidence and limitations.

See [CONTRIBUTING.md](CONTRIBUTING.md), [development protocol](docs/DEVELOPMENT.md)
and [research backlog](docs/BACKLOG.md).

## Data protection

This public repository deliberately contains only reusable code, documentation,
synthetic fixtures and non-sensitive aggregate measurements. Manuscripts,
book-specific semantic records, original private source witnesses, private research
archives, personal information, credentials and private conversation material
must not be committed, even to a branch or Git history. A prior private research
checkpoint and its book-specific regression suite are retained outside this
repository. Synthetic fixtures test the public adapter.

No code license has yet been selected by the repository owner. Public visibility
does not, by itself, grant unrestricted reuse or redistribution rights.
