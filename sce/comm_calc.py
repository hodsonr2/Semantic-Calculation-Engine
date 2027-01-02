"""Synthetic communication calculus over caller-attributed immutable events.

No connector, authentication, actual deadline clock, or permission decision.
The caller supplies verified authority assignments and a query scope.
"""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from types import MappingProxyType
from collections.abc import Mapping
from .engine import Fact, Program, Rule, State, digest, evaluate, intervene, require, valid_value

KINDS = frozenset({"notice","ack","claim","work_inactive","complete",
                   "review_approve","review_request_changes","ci_pass","ci_fail","retraction"})
ROLES = frozenset({"developer","owner","observer","ci"})
FIELDS = ("notice_posted","notice_acknowledged","work_active","work_completed",
          "deadline_elapsed","ci_green","peer_approved","head_current")

def _id(v):
    return isinstance(v,str) and bool(v) and v == v.strip()

def _time(v):
    try:
        t = datetime.fromisoformat(v.replace("Z","+00:00"))
    except (AttributeError,ValueError):
        raise ValueError("invalid timestamp") from None
    require(t.utcoffset() == timezone.utc.utcoffset(t), "timestamp must be UTC")
    return t

@dataclass(frozen=True)
class Event:
    event_id: str
    actor: str
    channel: str
    target_ref: str
    head_sha: str | None
    kind: str
    version: int
    payload_digest: str
    authority: str
    timestamp: str
    source_ref: str
    parent_id: str | None = None
    superseding_id: str | None = None

    def __post_init__(self):
        require(all(_id(v) for v in (self.event_id,self.actor,self.channel,self.target_ref,
                                    self.payload_digest,self.source_ref)), "invalid event identifier")
        require(self.head_sha is None or _id(self.head_sha), "invalid head")
        require(self.kind in KINDS and self.authority in ROLES, "invalid kind/authority")
        require(type(self.version) is int and self.version >= 1, "invalid version")
        _time(self.timestamp)
        require((self.kind == "ack") == (self.parent_id is not None), "ACK needs exact parent")
        require((self.kind == "retraction") == (self.superseding_id is not None),
                "retraction needs exact target")
        for v in (self.parent_id,self.superseding_id):
            require(v is None or (_id(v) and v != self.event_id), "invalid self reference")
        if self.kind in {"review_approve","review_request_changes","ci_pass","ci_fail"}:
            require(self.head_sha is not None, "review/CI requires exact head")

@dataclass(frozen=True)
class Query:
    target_ref: str
    candidate_head: str | None
    current_head: str | None
    notice_id: str | None
    peer: str
    ci_actor: str
    deadline_elapsed: bool | None = None

    def __post_init__(self):
        require(all(_id(v) for v in (self.target_ref,self.peer,self.ci_actor)), "invalid query")
        require(self.peer != self.ci_actor, "peer and CI actor must differ")
        require(all(v is None or _id(v) for v in (self.candidate_head,self.current_head,self.notice_id)),
                "invalid query reference")
        require(valid_value(self.deadline_elapsed), "invalid deadline evidence")

def _same_scope(a,b):
    return (a.channel,a.target_ref,a.head_sha) == (b.channel,b.target_ref,b.head_sha)

@dataclass(frozen=True)
class Snapshot:
    events: tuple[Event,...]
    authority: tuple[tuple[str,str],...]
    query: Query
    state: State
    evidence: Mapping
    retracted: tuple[str,...]
    rejected: tuple[tuple[str,str],...]

    def preserve(self):
        """Stable, JSON-friendly full replay record; not a compression claim."""
        return {"schema":1,"events":[asdict(e) for e in self.events],
                "authority":dict(self.authority),"query":asdict(self.query),
                "state":self.state.to_dict(),
                "evidence":{k:{"ids":list(v[0]),"reason":v[1]} for k,v in self.evidence.items()},
                "retracted":list(self.retracted),"rejected":[list(v) for v in self.rejected]}

def calculate(events, authority, query: Query):
    """Canonical closed-log reduction and actual SCE ternary evaluation.

    Authority mapping is a caller assertion, not identity verification.  Explicit
    retractions only; conflicting reports remain UNKNOWN rather than choosing
    arrival order or inventing cross-actor version order.
    """
    require(isinstance(authority,Mapping), "authority mapping required")
    authority = dict(authority)
    require(all(_id(k) and v in ROLES for k,v in authority.items()), "invalid authority mapping")
    require(isinstance(query,Query), "query required")
    idx = {}
    for e in events:
        require(isinstance(e,Event), "Event required")
        require(e.event_id not in idx or idx[e.event_id] == e, "conflicting event ID/envelope")
        idx[e.event_id] = e
    ordered = tuple(idx[k] for k in sorted(idx))
    rejected = {}
    def competent(e):
        return (authority.get(e.actor) == e.authority and
                e.authority != "observer")
    for e in ordered:
        if not competent(e):
            rejected[e.event_id] = "untrusted_authority"
        elif e.kind.startswith("review_") and e.authority != "developer":
            rejected[e.event_id] = "not_developer_review"
        elif e.kind.startswith("ci_") and e.authority != "ci":
            rejected[e.event_id] = "not_ci_authority"
        elif not e.kind.startswith("ci_") and e.kind != "retraction" and e.authority == "ci":
            rejected[e.event_id] = "ci_not_communication_authority"
    retracted = set()
    for e in ordered:
        if e.kind != "retraction" or e.event_id in rejected:
            continue
        prior = idx.get(e.superseding_id)
        if (prior is None or prior.event_id in rejected or prior.kind == "retraction"
                or e.actor != prior.actor or not _same_scope(e,prior)
                or e.version <= prior.version or _time(e.timestamp) < _time(prior.timestamp)):
            rejected[e.event_id] = "invalid_or_missing_retraction_target"
        else:
            retracted.add(prior.event_id)
    active = tuple(e for e in ordered if e.event_id not in rejected and e.event_id not in retracted
                   and e.kind != "retraction" and e.target_ref == query.target_ref)
    evidence = {}
    facts = {}
    def fact(k,value,ids=(),reason="declared_query"):
        facts[k]=value
        evidence[k]=(tuple(sorted(ids)),reason)
    def reduce(k, positives, negatives=()):
        p,n=tuple(positives),tuple(negatives)
        fact(k,True if p and not n else False if n and not p else None,
             [e.event_id for e in p+n],
             "conflict" if p and n else "observed" if p or n else "missing_applicable_evidence")
    notice = next((e for e in active if e.event_id == query.notice_id and e.kind=="notice"
                   and e.head_sha==query.candidate_head),None)
    reduce("notice_posted", [notice] if notice else [])
    reduce("notice_acknowledged",(e for e in active if notice is not None and e.kind=="ack"
            and e.parent_id==notice.event_id and e.actor==query.peer and e.actor!=notice.actor
            and _same_scope(e,notice) and _time(e.timestamp)>=_time(notice.timestamp)))
    peer_events = [e for e in active if e.actor==query.peer and e.authority=="developer"]
    # Work statements are about rival scopes only when their head agrees exactly
    # (including None for headless issue-level work).
    scoped=[e for e in peer_events if e.head_sha==query.candidate_head]
    reduce("work_active",(e for e in scoped if e.kind=="claim"),
           (e for e in scoped if e.kind=="work_inactive"))
    reduce("work_completed",(e for e in scoped if e.kind=="complete"))
    reduce("peer_approved",(e for e in scoped if e.kind=="review_approve" and query.candidate_head is not None),
           (e for e in scoped if e.kind=="review_request_changes" and query.candidate_head is not None))
    ci=[e for e in active if e.actor==query.ci_actor and e.authority=="ci"
        and e.head_sha==query.candidate_head and query.candidate_head is not None]
    reduce("ci_green",(e for e in ci if e.kind=="ci_pass"),(e for e in ci if e.kind=="ci_fail"))
    fact("deadline_elapsed",query.deadline_elapsed)
    fact("head_current",None if query.current_head is None or query.candidate_head is None
         else query.current_head==query.candidate_head)
    project = "communication:"+digest({"events":[asdict(e) for e in ordered],
                                       "authority":authority,"query":asdict(query)})
    program=Program(project,tuple(Fact(k,facts[k],"observation",
                  ",".join(evidence[k][0]) or evidence[k][1],k) for k in FIELDS),(
        Rule("communication_confirmed","and",("notice_posted","notice_acknowledged"),"posted and acknowledged"),
        Rule("no_active_work","not",("work_active",),"explicitly inactive work"),
        Rule("takeover_eligible","and",("deadline_elapsed","no_active_work"),"hypothetical takeover eligibility"),
        Rule("review_ready","and",("peer_approved","ci_green","head_current"),"hypothetical review readiness"),
    ))
    state,_=evaluate(program)
    return Snapshot(ordered,tuple(sorted(authority.items())),query,state,MappingProxyType(evidence),
                    tuple(sorted(retracted)),tuple(sorted(rejected.items())))

def hypothetical(snapshot: Snapshot, transaction):
    """Intervene on derived input facts, never append or modify an event."""
    return intervene(snapshot.state,transaction)

def compile_request(data):
    require(data.get("schema")==1, "unsupported request schema")
    return calculate(tuple(Event(**e) for e in data["events"]),data["authority"],Query(**data["query"]))

if __name__=="__main__":
    import argparse,json
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request",type=Path)
    args=parser.parse_args()
    print(json.dumps(compile_request(json.loads(args.request.read_text())).preserve(),indent=2))
