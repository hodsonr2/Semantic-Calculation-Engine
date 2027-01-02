import itertools
import unittest
from dataclasses import replace
from sce.comm_calc import Event, Query, calculate, hypothetical, compile_request

TRUST={"C":"developer","G":"developer","CI":"ci","O":"observer"}
def event(id,kind,actor="G",head="H1",target="pr/20",version=1,**kw):
    return Event(id,actor,kw.pop("channel","github"),target,head,kind,version,
                 kw.pop("payload_digest","same-body"),kw.pop("authority",TRUST[actor]),
                 kw.pop("timestamp","2027-01-01T00:00:00Z"),"fixture:"+id,**kw)
def query(head="H1",current="H1",notice="n",deadline=True):
    return Query("pr/20",head,current,notice,"G","CI",deadline)
N=event("n","notice","C")
A=event("a","ack",parent_id="n")
P=event("p","review_approve")
CI=event("ci","ci_pass","CI")
def binary_completions(v):
    return (False,True) if v is None else (v,)

class CommCalcTests(unittest.TestCase):
    def test_receipt_without_agreement_completion_or_permission(self):
        s=calculate([N,A],TRUST,query())
        self.assertIs(s.state.values["communication_confirmed"],True)
        for k in ("peer_approved","work_completed","review_ready","takeover_eligible"):
            self.assertIsNone(s.state.values[k])
        self.assertEqual(s.evidence["notice_acknowledged"][0],("a",))

    def test_exact_join_stale_wrong_actor_or_wrong_channel(self):
        stale=replace(P,head_sha="H0")
        s=calculate([N,A,stale,CI],TRUST,query())
        self.assertIsNone(s.state.values["review_ready"])
        self.assertIs(s.state.values["ci_green"],True)
        self.assertIs(calculate([N,A,P,CI],TRUST,query()).state.values["review_ready"],True)
        self.assertIs(calculate([N,A,P,CI],TRUST,query(current="H0")).state.values["review_ready"],False)
        for a in [replace(A,head_sha="H0"),replace(A,parent_id="missing"),
                  replace(A,actor="C"),replace(A,channel="drive"),
                  replace(A,timestamp="2026-12-31T23:59:59Z")]:
            s=calculate([N,a],TRUST,query())
            self.assertIsNone(s.state.values["notice_acknowledged"])
        self.assertIsNone(calculate([A],TRUST,query()).state.values["notice_acknowledged"])
        self.assertIsNone(calculate([N,A],TRUST,query(head="H0",current="H0")).state.values["communication_confirmed"])

    def test_dedup_permutation_and_full_envelope_conflict(self):
        reference=calculate([N,A,P,CI],TRUST,query()).preserve()
        for seq in itertools.permutations([N,A,P,CI]):
            self.assertEqual(calculate([*seq,seq[0]],TRUST,query()).preserve(),reference)
        for mutation in [dict(head_sha="H0"),dict(actor="C"),dict(target_ref="pr/21"),
                         dict(kind="review_request_changes"),dict(authority="observer"),
                         dict(version=2),dict(payload_digest="different"),dict(source_ref="different")]:
            with self.assertRaises(ValueError): calculate([P,replace(P,**mutation)],TRUST,query())

    def test_retraction_and_conflicts_keep_history(self):
        c=event("claim","claim")
        stop=event("withdraw","retraction",version=2,superseding_id="claim")
        before=calculate([c],TRUST,query()); saved=before.preserve()
        self.assertIs(before.state.values["work_active"],True)
        after=calculate([stop,c],TRUST,query())
        self.assertIsNone(after.state.values["work_active"])
        self.assertEqual(after.retracted,("claim",))
        self.assertEqual(len(after.events),2)
        self.assertEqual(before.preserve(),saved)
        for bad in [replace(stop,actor="C"),replace(stop,head_sha="H0"),
                    replace(stop,version=1),replace(stop,superseding_id="missing")]:
            x=calculate([c,bad],TRUST,query())
            self.assertIs(x.state.values["work_active"],True)
            self.assertIn("withdraw",dict(x.rejected))
        opposed=event("neg","work_inactive",version=2)
        conflict=calculate([c,opposed],TRUST,query())
        self.assertIsNone(conflict.state.values["work_active"])
        self.assertEqual(conflict.evidence["work_active"],(("claim","neg"),"conflict"))
        self.assertIs(calculate([opposed],TRUST,query()).state.values["takeover_eligible"],True)

    def test_untrusted_authority_and_negative_review(self):
        fake=replace(P,authority="owner")
        s=calculate([fake,CI],TRUST,query())
        self.assertIsNone(s.state.values["review_ready"])
        self.assertEqual(dict(s.rejected)["p"],"untrusted_authority")
        neg=event("neg","review_request_changes")
        self.assertIs(calculate([neg,CI],TRUST,query()).state.values["review_ready"],False)
        self.assertIsNone(calculate([neg,P,CI],TRUST,query()).state.values["review_ready"])
        done=event("done","complete")
        self.assertIs(calculate([done],TRUST,query()).state.values["work_completed"],True)
        self.assertIsNone(calculate([done],TRUST,query()).state.values["work_active"])

    def test_silence_and_immutable_hypothetical_unrelated_facts(self):
        b=calculate([N,P,CI],TRUST,query())
        frozen=b.preserve()
        self.assertIsNone(b.state.values["takeover_eligible"])
        tx={"id":"hyp","expected_state_sha256":b.state.sha256,
            "changes":[{"id":"notice_acknowledged","old":None,"new":True}]}
        after,report=hypothetical(b,tx)
        self.assertEqual(set(report["changed"]),{"notice_acknowledged","communication_confirmed"})
        self.assertEqual(after.kind,"counterfactual")
        self.assertEqual(b.preserve(),frozen)
        self.assertEqual(after.values["review_ready"],b.state.values["review_ready"])
        self.assertIsNone(after.values["takeover_eligible"])

    def test_288_keyed_review_cases_independent_boolean_world_oracle(self):
        n=0; counts={True:0,False:0,None:0}
        vals=(True,False,None)
        for h,ahead,chead,av,cv,competent,revoked in itertools.product(
                ("H0","H1"),("H0","H1"),("H0","H1"),vals,vals,(False,True),(False,True)):
            es=[]
            if av is not None:
                p=event("p","review_approve" if av else "review_request_changes",head=ahead,
                        authority="developer" if competent else "observer")
                es.append(p)
                if revoked:es.append(event("r","retraction",head=ahead,version=2,superseding_id="p"))
            if cv is not None:
                es.append(event("ci","ci_pass" if cv else "ci_fail","CI",head=chead))
            aa=av if h==ahead and competent and not revoked else None
            cc=cv if h==chead else None
            poss={x and y for x in binary_completions(aa) for y in binary_completions(cc)}
            expected=next(iter(poss)) if len(poss)==1 else None
            counts[expected]+=1
            self.assertIs(calculate(es,TRUST,query(h,h)).state.values["review_ready"],expected)
            n+=1
        self.assertEqual(n,288)
        self.assertEqual(counts,{True:2,False:58,None:228})

    def test_4096_same_id_and_body_digest_envelope_pairs(self):
        variants=[replace(P,actor=actor,target_ref=target,head_sha=head,kind=kind,
                          authority=authority,version=version)
                  for actor,target,head,kind,authority,version in itertools.product(
                      ("C","G"),("pr/20","pr/21"),("H0","H1"),
                      ("review_approve","review_request_changes"),("developer","observer"),(1,2))]
        exact=conflicts=0
        for i,a in enumerate(variants):
            for j,b in enumerate(variants):
                if i==j:
                    self.assertEqual(len(calculate([a,b],TRUST,query()).events),1)
                    exact+=1
                else:
                    with self.assertRaises(ValueError): calculate([a,b],TRUST,query())
                    conflicts+=1
        self.assertEqual((exact,conflicts),(64,4032))

    def test_json_fixture_and_nonmatching_other_target(self):
        import json
        from pathlib import Path
        data=json.loads((Path(__file__).parent.parent/"fixtures"/"comm_calc.json").read_text())
        result=compile_request(data)
        self.assertIs(result.state.values["communication_confirmed"],True)
        self.assertIsNone(result.state.values["review_ready"])
        self.assertEqual(calculate([N,A,P,CI,replace(P,event_id="other",target_ref="pr/99",kind="review_request_changes")],
                                   TRUST,query()).state.values["review_ready"],True)

if __name__=="__main__":
    unittest.main()
