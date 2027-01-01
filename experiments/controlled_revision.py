"""Public synthetic application and controls for controlled_revision v1."""
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sce.controlled_revision import AuditPlan, audit, extract
from sce.engine import canonical, digest
from sce.legacy import expand, factorize
from sce.revision import Manuscript, Paragraph, revise


def manuscript(texts):
    return Manuscript("demo", "concise", tuple(
        Paragraph(str(i), text, ("c" + str(i),)) for i, text in enumerate(texts)))


def transaction(doc, text, i):
    p = doc.paragraphs[i]
    return {"mode": "revision", "expected_manuscript_sha256": doc.sha256,
            "allowed_paragraphs": [p.id],
            "replacements": [{"id": p.id, "expected_old_text_sha256": digest(p.text),
                              "text": text, "declared_claim_ids": list(p.claim_ids)}]}


def cases():
    fixture = json.loads((ROOT / "fixtures/controlled_revision.json").read_text())
    out = {}
    for mode, source, variants in fixture:
        original = manuscript([source])
        for label, text, status, form in variants:
            edited, _ = revise(original, transaction(original, text, 0))
            result = audit(original, edited)["paragraphs"]["0"]
            assert (result["status"], result["form_changed"]) == (status, form)
            out[mode + "/" + label] = {
                "status": result["status"], "form_changed": result["form_changed"],
                "same_words": sorted(source.replace(".", "").split()) ==
                              sorted(text.replace(".", "").split())}
    return out


def workload():
    source = manuscript([f"Node{i} warned Port{i}." for i in range(200)])
    changes = [transaction(source, f"Port{i} warned Node{i}.", i) for i in range(50)]
    return canonical([source.to_dict(), changes])


def trial(data, mode):
    raw, changes = json.loads(data)
    source = Manuscript.from_dict(raw)
    plan = None if mode == "cold" else AuditPlan(source)
    results = []
    for patch in changes:
        revised, _ = revise(source, patch)
        result = (audit(source, revised) if plan is None
                  else plan.check(revised, reuse=mode == "reuse"))
        results.append(canonical(result))
    return results


def timing():
    data = workload()
    samples = {k: [] for k in ("cold", "source_once", "reuse")}
    reference = trial(data, "cold")
    for i, record in enumerate(reference):
        result = json.loads(record)
        assert [p for p, r in result["paragraphs"].items() if r["status"] != "match"] == [str(i)]
    for i in range(9):
        modes = list(samples)
        for mode in modes[i % 3:] + modes[:i % 3]:
            start = perf_counter_ns()
            results = trial(data, mode)
            elapsed = perf_counter_ns() - start
            assert results == reference
            samples[mode].append(round(elapsed / 1e6, 3))
    return {"input_bytes": len(data), "ms": samples,
            "median_ms": {k: median(v) for k, v in samples.items()}}


def storage(prefix):
    texts = [f"{prefix}{i%8} must not warn {prefix}{(i+1)%8}." for i in range(200)]
    rows = []
    for i, text in enumerate(texts):
        ((time, left, op, right, modal, neg),), forms = extract(text)
        rows.append(dict(id=i, time=time, left=left, operator=op, right=right,
                         modal=modal, neg=neg, form=forms[0]))
    out = {"source_text_bytes": len("\n\n".join(texts).encode())}
    for use_dict in (False, True):
        times = []
        for _ in range(21):
            start = perf_counter_ns()
            data = canonical(factorize(rows) if use_dict else rows)
            decoded = json.loads(data)
            recovered = expand(decoded) if use_dict else decoded
            times.append(perf_counter_ns() - start)
            assert recovered == rows
        out["factored" if use_dict else "flat"] = {
            "bytes": len(data), "zlib_bytes": len(zlib.compress(data)),
            "median_encode_decode_us": round(median(times) / 1000, 1)}
    return out


def turnover():
    # Equal corruption marginals. In shared, both teams lose all eight
    # copies together on 2/8 rounds. In dispersed each worker sees two
    # bad copies over eight rounds, with exactly two bad per team per round.
    good, bad = "Kite warned Vale.", "Vale warned Kite."
    out = {}
    costs = {}
    for mode in ("retained", "fresh", "dispersed", "shared", "missing", "placebo", "placebo_twice"):
        start = perf_counter_ns()
        checks = 0
        retained = [AuditPlan(manuscript([good])) for _ in range(16)] if mode == "retained" else []
        votes = []
        for tick in range(8):
            # Two alternatives per round. A new verifier has no private history.
            teams = [[0, 0], [0, 0]]
            for worker in range(16):
                corrupt = ((mode == "shared" and tick < 2) or
                           (mode == "dispersed" and (worker + tick) % 8 < 2))
                evidence = "Unavailable." if mode == "missing" else bad if corrupt else good
                if mode.startswith("placebo"):
                    # Same length and syntax as good, no task-specific reference.
                    evidence = "Pine warned Reef."
                plan = retained[worker] if retained else AuditPlan(manuscript([evidence]))
                for k, candidate in enumerate((good, bad)):
                    for _ in range(2 if mode == "placebo_twice" else 1):
                        result = plan.check(manuscript([candidate]), reuse=False)
                        checks += 1
                    teams[worker // 8][k] += result["status"] == "match"
            votes.append([min(pair) for pair in zip(*teams)])
        out[mode] = {q: [sum(a >= q for a, b in votes), sum(b >= q for a, b in votes)]
                     for q in (2, 6, 8)}
        costs[mode] = {"checks": checks, "elapsed_us": (perf_counter_ns() - start) // 1000}
    assert out["placebo"] == out["placebo_twice"] == out["missing"]
    assert out["retained"] == out["fresh"]
    assert out["dispersed"][6] == [8, 0] and out["shared"][6] == [6, 2]
    assert out["missing"][6] == [0, 0]
    return {"commits": out, "cost": costs}


if __name__ == "__main__":
    print(json.dumps({"experiment": "controlled-revision-v1", "python": sys.version.split()[0],
                      "revisions": cases(), "fifty_revisions": timing(),
                      "short": storage("N"), "long": storage("ObservationStation"),
                      "quorum_good_bad": turnover()}, indent=2))
