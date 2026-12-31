"""Scoped text revision, with exact preservation outside requested intervals.

This module enforces declared textual/ledger constraints, NOT semantic equivalence
or literary voice. The replacement candidate still requires independent review.
"""
from dataclasses import dataclass
from .engine import require, digest
import re

@dataclass(frozen=True)
class Paragraph:
    id: str
    text: str
    claim_ids: tuple[str, ...] = ()
    protected_phrases: tuple[str, ...] = ()

@dataclass(frozen=True)
class Manuscript:
    project: str
    voice_contract: str
    paragraphs: tuple[Paragraph, ...]

    def __post_init__(self):
        require(bool(self.project.strip()) and bool(self.voice_contract.strip()), "missing project or voice contract")
        require(len({p.id for p in self.paragraphs}) == len(self.paragraphs), "duplicate paragraph")
        for p in self.paragraphs:
            require(bool(p.id.strip()) and bool(p.text.strip()), "empty paragraph")
            require(not re.search(r"\n\s*\n", p.text), "embedded paragraph break")
            require(len(p.claim_ids) == len(set(p.claim_ids)), "duplicate declared claim")
            require(all(isinstance(x,str) and bool(x.strip()) for x in p.claim_ids+p.protected_phrases), "invalid declared constraint")
            require(all(x in p.text for x in p.protected_phrases), "protected phrase absent")

    def to_dict(self):
        return {"schema":1, "project":self.project, "voice_contract":self.voice_contract,
                "paragraphs":[{"id":p.id,"text":p.text,"claim_ids":list(p.claim_ids),
                               "protected_phrases":list(p.protected_phrases)} for p in self.paragraphs]}

    @classmethod
    def from_dict(cls, data):
        require(data["schema"]==1,"unsupported manuscript schema")
        return cls(data["project"],data["voice_contract"],tuple(Paragraph(p["id"],p["text"],
                   tuple(p["claim_ids"]),tuple(p["protected_phrases"])) for p in data["paragraphs"]))

    @property
    def sha256(self):
        return digest(self.to_dict())

def revise(manuscript, transaction):
    """A revision can only change explicitly scoped paragraph text.

    Claim IDs are user/annotator declarations. Identity of those labels provides no
    proof the new paragraph entails them. The replacement stays a candidate.
    """
    require(transaction["mode"]=="revision","revision operation cannot silently switch into book generation")
    require(transaction["expected_manuscript_sha256"]==manuscript.sha256, "stale manuscript")
    scope = transaction["allowed_paragraphs"]
    require(isinstance(scope,list) and bool(scope) and len(scope)==len(set(scope)),"invalid scope")
    originals={p.id:p for p in manuscript.paragraphs}
    require(set(scope)<=set(originals),"unknown paragraph")
    patches=transaction["replacements"]
    require(isinstance(patches,list) and len(patches)==len(scope),"scope/replacement mismatch")
    proposed={}
    for patch in patches:
        i=patch["id"]
        require(i in scope and i not in proposed,"out-of-scope or duplicate paragraph")
        old=originals[i]
        require(digest(old.text)==patch["expected_old_text_sha256"],"stale paragraph text")
        require(isinstance(patch["text"],str) and patch["text"]!=old.text,"invalid or no-op replacement")
        require(tuple(patch["declared_claim_ids"])==old.claim_ids,"claimed content changed; requires separate review")
        require(all(x in patch["text"] for x in old.protected_phrases),"protected phrase removed")
        proposed[i]=Paragraph(i,patch["text"],old.claim_ids,old.protected_phrases)
    result=Manuscript(manuscript.project,manuscript.voice_contract,tuple(proposed.get(p.id,p) for p in manuscript.paragraphs))
    return result,{"status":"candidate; voice and semantic fidelity not adjudicated",
                   "changed_paragraphs":sorted(proposed),
                   "unchanged_paragraphs":[p.id for p in manuscript.paragraphs if p.id not in proposed],
                   "declared_claim_inventory_preserved":True,
                   "voice_contract_preserved":True}

def render(manuscript):
    return "\n\n".join(p.text for p in manuscript.paragraphs)
