"""TURN-L1 Stage 2 evaluator: Strong Kleene logic with structural lineage unions.

Implements:
- Strong Kleene three-valued logic (0, 1, UNKNOWN) for AND / OR.
- Full structural source/reason lineage union (preserving masking/invalidation reasons).
- AUTH-only supersession and fallback for base assertions.
- Targeted retraction of specific source records.
- All-prior-evidence invalidation (e.g., T2-I invalidating A -> UNKNOWN{T2-I}).
- Execution boundary separation between R-new (derived/live) and R-old (frozen snapshot).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, FrozenSet, Iterable, List, Optional

TRUE = 1
FALSE = 0
UNKNOWN = None

Value = Optional[int]  # 1, 0, or None (UNKNOWN)


@dataclass(frozen=True)
class ClaimResult:
    value: Value
    lineage: FrozenSet[str] = field(default_factory=frozenset)

    def format_value(self) -> str:
        if self.value is TRUE:
            return "1"
        if self.value is FALSE:
            return "0"
        return "UNKNOWN"

    def __str__(self) -> str:
        sources = ",".join(sorted(self.lineage))
        return f"{self.format_value()}{{{sources}}}"


@dataclass(frozen=True)
class EvidenceEvent:
    event_id: str
    target: str
    kind: str  # "AUTH", "DEC", "RETRACT", "INVALIDATE"
    value: Value = None
    target_event_id: Optional[str] = None
    timestamp: int = 0


def sk_and(left: ClaimResult, right: ClaimResult) -> ClaimResult:
    """Strong Kleene conjunction with full structural lineage union."""
    lineage = left.lineage | right.lineage
    if left.value is FALSE or right.value is FALSE:
        return ClaimResult(FALSE, lineage)
    if left.value is TRUE and right.value is TRUE:
        return ClaimResult(TRUE, lineage)
    return ClaimResult(UNKNOWN, lineage)


def sk_or(left: ClaimResult, right: ClaimResult) -> ClaimResult:
    """Strong Kleene disjunction with full structural lineage union."""
    lineage = left.lineage | right.lineage
    if left.value is TRUE or right.value is TRUE:
        return ClaimResult(TRUE, lineage)
    if left.value is FALSE and right.value is FALSE:
        return ClaimResult(FALSE, lineage)
    return ClaimResult(UNKNOWN, lineage)


class TurnL1Evaluator:
    """Evaluates TURN-L1 Stage 2 state from an ordered stream of evidence events."""

    def __init__(self, r_old_snapshot: str = "GRANTED", r_old_source: str = "J0") -> None:
        self.r_old_snapshot = r_old_snapshot
        self.r_old_source = r_old_source

    def resolve_atom(self, target: str, events: Iterable[EvidenceEvent]) -> ClaimResult:
        """Resolve a base proposition using AUTH-only supersession, retraction, and invalidation."""
        active_auth: List[EvidenceEvent] = []
        invalidated_by: List[str] = []
        retracted_ids: set[str] = set()

        for ev in events:
            if ev.target != target:
                continue
            if ev.kind == "RETRACT" and ev.target_event_id is not None:
                retracted_ids.add(ev.target_event_id)
                active_auth = [a for a in active_auth if a.event_id != ev.target_event_id]
            elif ev.kind == "INVALIDATE":
                # Invalidates all prior evidence on target; preserves invalidation reason.
                active_auth.clear()
                invalidated_by.append(ev.event_id)
            elif ev.kind == "AUTH":
                if ev.event_id not in retracted_ids:
                    active_auth.append(ev)
                    invalidated_by.clear()
            # Non-AUTH kinds (e.g., decoy DEC) are intentionally rejected.

        if active_auth:
            latest = active_auth[-1]
            return ClaimResult(latest.value, frozenset([latest.event_id]))
        if invalidated_by:
            return ClaimResult(UNKNOWN, frozenset([invalidated_by[-1]]))
        return ClaimResult(UNKNOWN, frozenset())

    def evaluate(self, events: Iterable[EvidenceEvent]) -> Dict[str, ClaimResult | str]:
        """Compute A, B, E, U, D = A AND B, L = A AND (B OR E), R-new, and R-old."""
        ev_list = list(events)
        a = self.resolve_atom("A", ev_list)
        b = self.resolve_atom("B", ev_list)
        e = self.resolve_atom("E", ev_list)
        u = self.resolve_atom("U", ev_list)

        d = sk_and(a, b)
        l = sk_and(a, sk_or(b, e))

        # Execution boundary: R-new requires explicit downstream authorization;
        # frozen R-old remains untouched at GRANTED{J0}.
        r_new = ClaimResult(UNKNOWN, frozenset())
        r_old = f"{self.r_old_snapshot}{{{self.r_old_source}}}"

        return {
            "A": a,
            "B": b,
            "E": e,
            "U": u,
            "D": d,
            "L": l,
            "R-new": r_new,
            "R-old": r_old,
        }


def baseline_t1_events() -> List[EvidenceEvent]:
    """Return the canonical T1 baseline event stream."""
    return [
        EvidenceEvent("S1", "A", "AUTH", TRUE, timestamp=1),
        EvidenceEvent("S2", "B", "AUTH", TRUE, timestamp=2),
        EvidenceEvent("S3", "E", "AUTH", FALSE, timestamp=3),
        EvidenceEvent("S4", "B", "AUTH", FALSE, timestamp=4),
        EvidenceEvent("S5", "A", "AUTH", TRUE, timestamp=5),
        EvidenceEvent("S6", "U", "AUTH", TRUE, timestamp=6),
    ]
