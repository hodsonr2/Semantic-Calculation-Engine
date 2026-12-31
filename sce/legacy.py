"""Lossless adapter for the existing Way of the Father checkpoint.

Relation rows stay provisional. No automatic equivalence/coreference is assumed.
"""
import json
from pathlib import Path
from .engine import require, digest, canonical

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def import_way_of_father(folder):
    folder = Path(folder)
    state = read(folder / "state_current.json")
    original = read(folder / "flat_partial.json")
    graph = read(folder / "graph_partial.json")
    witness = read(folder / "Round2_Locked_Source_Witness.json")
    require(digest(witness["chapters"]) == witness["chapter_manifest_sha256"] == state["source_manifest_sha256"], "source lock drift")
    imported = []
    for ch, section in original["chapters"].items():
        nodes = graph["chapters"][ch]["nodes"]
        decoded = [[p,i,s,t,nodes[l],op,nodes[r],m,pv] for p,i,s,t,l,op,r,m,pv in graph["chapters"][ch]["edges"]]
        require(decoded == section["rows"], "graph/flat mismatch")
        for parent, ai, src, typ, left, op, right, mod, prov in decoded:
            atom = state["chapters"][ch][parent]["atoms"][ai]
            require(atom["tuple"] == [ai,src,typ,left,op,right,mod] and atom["provenance"] == prov, "state/export mismatch")
            imported.append({"project":"way_of_the_father", "chapter":ch, "parent":parent, "id":ai,
                             "source_span":src, "relation_type":typ, "left":left, "operator":op,
                             "right":right, "modality":mod, "provenance":prov, "status":"interpretation",
                             "review_status":"proposed"})
    require(len({a["id"] for a in imported}) == len(imported), "duplicate atom")
    count = sum(len(p["atoms"]) for c in state["chapters"].values() for p in c.values())
    require(len(imported) == count, "omitted relation")
    return imported

def factorize(rows):
    """Intern exact left/right labels; never collapse distinct relation qualifiers."""
    labels = sorted({r[k] for r in rows for k in ("left", "right")})
    lookup = {s:i for i,s in enumerate(labels)}
    return {"labels":labels,"rows":[{**r,"left":lookup[r["left"]],"right":lookup[r["right"]]} for r in rows]}

def expand(encoded):
    labels = encoded["labels"]
    out = []
    for r in encoded["rows"]:
        require(all(type(r[k]) is int and 0 <= r[k] < len(labels) for k in ("left","right")), "invalid label reference")
        out.append({**r,"left":labels[r["left"]],"right":labels[r["right"]]})
    return out
