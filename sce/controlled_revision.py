"""Optional, conservative check after revision.revise, for controlled text only.

Entities are case-sensitive identifiers. The ordered relation sequence, including
repetitions, is the invariant. No pronoun resolution, temporal inference or
literary judgment. 'match' is restricted to this grammar and these fields.
"""
from __future__ import annotations

import re

from .engine import require
from .revision import Manuscript

# Explicit past participles, not a suffix heuristic.
_VERBS = {"warn": "warned", "thank": "thanked", "inspect": "inspected",
          "notify": "notified", "approve": "approved", "reject": "rejected",
          "visit": "visited", "follow": "followed", "observe": "observed"}
_PAST = {past: base for base, past in _VERBS.items()}
_CLAUSE = re.compile(
    r"(?:(Before noon|After noon|At dusk), )?"
    r"([A-Z][A-Za-z0-9]*) "
    r"(?:(must|may) )?(?:(did|was) )?(not )?(be )?"
    r"([a-z]+) (by )?([A-Z][A-Za-z0-9]*)"
)


def extract(text: str):
    """Return immutable ordered rows and grammatical forms, or None on any gap.

    Row = (time label, actor, verb, target, modal, explicit negation).
    'may not' retains both markers without resolving their possible readings.
    """
    text = " ".join(text.split())
    if not text.endswith("."):
        return None
    rows, forms = [], []
    for sentence in text[:-1].split(". "):
        match = _CLAUSE.fullmatch(sentence)
        if not match:
            return None
        time, subject, modal, aux, neg, be, verb, by, obj = match.groups()
        if by:
            if modal:
                if aux or not be:
                    return None
            elif aux != "was" or be:
                return None
            subject, obj = obj, subject
            verb = _PAST.get(verb)
        elif be or aux == "was":
            return None
        elif modal:
            if aux:
                return None
        elif aux or neg:
            if aux != "did" or not neg:
                return None
        else:
            verb = _PAST.get(verb)
        if verb not in _VERBS:
            return None
        rows.append((time or "", subject, verb, obj, modal or "", bool(neg)))
        forms.append("passive" if by else "active")
    return tuple(rows), tuple(forms)


def _compare(before, after):
    if before is None or after is None:
        return {"status": "unknown", "form_changed": None,
                "source_parsed": before is not None, "candidate_parsed": after is not None}
    old, old_forms = before
    new, new_forms = after
    result = {"status": "match" if old == new else "changed",
              "form_changed": set(old_forms) != set(new_forms)}
    if old != new:
        result.update(source=old, candidate=new)
    return result


class AuditPlan:
    """Cache only source parses. Check each candidate against that fixed source."""

    def __init__(self, source: Manuscript):
        require(bool(source.paragraphs), "empty manuscript")
        self._source = Manuscript(source.project, source.voice_contract, tuple(source.paragraphs))
        self._parsed = tuple(extract(p.text) for p in source.paragraphs)

    def check(self, candidate: Manuscript, *, reuse=True):
        """Check content, not revision authorization. Form compares sets per paragraph."""
        source = self._source
        require(source.project == candidate.project, "different project")
        require(source.voice_contract == candidate.voice_contract, "different voice contract")
        require(len(source.paragraphs) == len(candidate.paragraphs), "paragraph count changed")
        results = {}
        for p, q, old in zip(source.paragraphs, candidate.paragraphs, self._parsed):
            require(p.id == q.id, "paragraph identity or order changed")
            new = old if reuse and p.text == q.text else extract(q.text)
            results[p.id] = _compare(old, new)
        statuses = {r["status"] for r in results.values()}
        overall = "changed" if "changed" in statuses else "unknown" if "unknown" in statuses else "match"
        return {"status": overall, "paragraphs": results}


def audit(source: Manuscript, candidate: Manuscript):
    """Reference path with no reuse of any parsed text."""
    return AuditPlan(source).check(candidate, reuse=False)
