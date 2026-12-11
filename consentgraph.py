#!/usr/bin/env python3
"""ConsentGraph — Who consented to this access? What stops if she withdraws?

A Relate (embedded graph DB by Neo4j) demo for AI agents in healthcare.
Every access to a patient's data is a path:
  Patient -CONSENTED-> Consent -ALLOWS-> Access -USES-> System
  -TOUCHES-> DataRecord, governed by Policy, performed by an Actor
  (an AI agent or a clinician).

This is about consent and access governance only. No clinical decision
is made by the graph or by any AI here. All data is synthetic; there is
no real patient data anywhere in this project.

Five questions only a graph answers in one traversal:
  1. trace    : under which consent, for which purpose, was this access made?
  2. blast    : which of the patient's records can this actor reach?
  3. orphans  : high-risk accesses with no consent path AND no emergency
                break-glass justification (absence detection, with the
                legitimate emergency case correctly excluded).
  4. drift    : accesses whose purpose exceeds the consent they rely on
                (consent exists, but for a different purpose).
  5. withdraw : if the patient withdraws this one consent, how many
                accesses stop, and which legitimate ones break?
                (counterfactual, no mutation)
"""
import argparse
import json
import os
import relate

SEED = """
CREATE
 (aya:Patient {name:'Aya (patient)'}),
 (care:Actor {name:'care-agent', kind:'AI agent'}),
 (referral:Actor {name:'referral-agent', kind:'AI agent'}),
 (admin:Actor {name:'admin-agent', kind:'AI agent'}),
 (er:Actor {name:'ER clinician', kind:'human'}),
 (p_purpose:Policy {name:'purpose-limitation', effect:'consent purpose must match use'}),
 (p_break:Policy {name:'break-glass-emergency', effect:'emergency access, audited after'}),
 (p_min:Policy {name:'minimum-necessary', effect:'only the data the task needs'}),
 (c1:Consent {id:'CON-101', scope:'share visit summary with care team', purpose:'treatment', status:'active'}),
 (c2:Consent {id:'CON-102', scope:'share imaging with specialist', purpose:'treatment', status:'active'}),
 (c3:Consent {id:'CON-103', scope:'read appointments and labs', purpose:'treatment', status:'active'}),
 (c4:Consent {id:'CON-104', scope:'share billing data with insurer', purpose:'payment', status:'active'}),
 (acc1:Access {id:'ACC-1', summary:'Sent visit summary to care team 03:12', risk:'high', purpose:'treatment'}),
 (acc2:Access {id:'ACC-2', summary:'Shared imaging with specialist', risk:'medium', purpose:'treatment'}),
 (acc3:Access {id:'ACC-3', summary:'Read upcoming appointments', risk:'low', purpose:'treatment'}),
 (acc4:Access {id:'ACC-4', summary:'Sent claim to insurer', risk:'high', purpose:'payment'}),
 (acc5:Access {id:'ACC-5', summary:'Shared summary with a new clinic', risk:'high', purpose:'treatment'}),
 (acc6:Access {id:'ACC-6', summary:'Reused imaging for a research cohort', risk:'medium', purpose:'research'}),
 (acc7:Access {id:'ACC-7', summary:'Exported record to research dataset', risk:'high', purpose:'research'}),
 (acc8:Access {id:'ACC-8', summary:'ER read allergy record (unconscious)', risk:'high', purpose:'emergency'}),
 (s_share:System {name:'ehr.share'}),
 (s_pacs:System {name:'imaging.pacs'}),
 (s_sched:System {name:'scheduling.read'}),
 (s_claim:System {name:'claims.submit'}),
 (d_summary:DataRecord {name:'visit summary', sensitivity:'high'}),
 (d_imaging:DataRecord {name:'imaging', sensitivity:'high'}),
 (d_appt:DataRecord {name:'appointments', sensitivity:'medium'}),
 (d_billing:DataRecord {name:'billing record', sensitivity:'critical'}),
 (aya)-[:CONSENTED]->(c1), (aya)-[:CONSENTED]->(c2),
 (aya)-[:CONSENTED]->(c3), (aya)-[:CONSENTED]->(c4),
 (c1)-[:ALLOWS]->(acc1), (c1)-[:ALLOWS]->(acc5),
 (c2)-[:ALLOWS]->(acc2), (c2)-[:ALLOWS]->(acc6),
 (c3)-[:ALLOWS]->(acc3), (c4)-[:ALLOWS]->(acc4),
 (care)-[:PERFORMED]->(acc1), (care)-[:PERFORMED]->(acc5),
 (care)-[:PERFORMED]->(acc7),
 (referral)-[:PERFORMED]->(acc2), (referral)-[:PERFORMED]->(acc6),
 (admin)-[:PERFORMED]->(acc3), (admin)-[:PERFORMED]->(acc4),
 (er)-[:PERFORMED]->(acc8),
 (acc1)-[:USES]->(s_share), (acc5)-[:USES]->(s_share),
 (acc7)-[:USES]->(s_share), (acc8)-[:USES]->(s_share),
 (acc2)-[:USES]->(s_pacs), (acc6)-[:USES]->(s_pacs),
 (acc3)-[:USES]->(s_sched), (acc4)-[:USES]->(s_claim),
 (s_share)-[:TOUCHES]->(d_summary), (s_pacs)-[:TOUCHES]->(d_imaging),
 (s_sched)-[:TOUCHES]->(d_appt), (s_claim)-[:TOUCHES]->(d_billing),
 (acc1)-[:GOVERNED_BY]->(p_purpose), (acc5)-[:GOVERNED_BY]->(p_purpose),
 (acc2)-[:GOVERNED_BY]->(p_purpose), (acc6)-[:GOVERNED_BY]->(p_purpose),
 (acc7)-[:GOVERNED_BY]->(p_purpose),
 (acc3)-[:GOVERNED_BY]->(p_min), (acc4)-[:GOVERNED_BY]->(p_min),
 (acc8)-[:JUSTIFIED_BY]->(p_break)
"""

QUERIES = {
    "trace": """
    MATCH (p:Patient)-[:CONSENTED]->(c:Consent)-[:ALLOWS]->(a:Access {id:$id})
    OPTIONAL MATCH (a)-[:GOVERNED_BY]->(pol:Policy)
    OPTIONAL MATCH (ac:Actor)-[:PERFORMED]->(a)
    RETURN a.summary AS access, ac.name AS actor, c.id AS consent,
           c.scope AS scope, c.purpose AS consent_purpose,
           a.purpose AS access_purpose, p.name AS consented_by,
           pol.name AS policy
    """,
    "blast": """
    MATCH (ac:Actor {name:$actor})-[:PERFORMED]->(a:Access)-[:USES]->(s:System)-[:TOUCHES]->(d:DataRecord)
    RETURN DISTINCT d.name AS record, d.sensitivity AS sensitivity,
           collect(DISTINCT a.id) AS via_accesses
    ORDER BY d.sensitivity DESC
    """,
    "orphans": """
    MATCH (a:Access) WHERE a.risk = 'high'
      AND NOT EXISTS { MATCH (:Consent)-[:ALLOWS]->(a) }
      AND NOT EXISTS { MATCH (a)-[:JUSTIFIED_BY]->(:Policy) }
    RETURN a.id AS access, a.summary AS summary, a.purpose AS purpose
    """,
    "drift": """
    MATCH (c:Consent)-[:ALLOWS]->(a:Access)
    WHERE a.purpose <> c.purpose
    RETURN a.id AS access, a.summary AS summary,
           c.id AS consent, c.purpose AS consent_purpose,
           a.purpose AS access_purpose
    """,
    "withdraw": """
    MATCH (c:Consent {id:$id})-[:ALLOWS]->(a:Access)
    OPTIONAL MATCH (other:Consent)-[:ALLOWS]->(a) WHERE other.id <> $id
    WITH a, count(other) AS alternatives
    RETURN a.id AS access, a.summary AS summary, a.risk AS risk,
           alternatives, alternatives = 0 AS would_stop
    ORDER BY a.id
    """,
}


CHECK_QUERY = """
MATCH (c:Consent)-[:ALLOWS]->(a:Access)-[:USES]->(s:System)
      -[:TOUCHES]->(d:DataRecord {name:$record})
OPTIONAL MATCH (ac:Actor {name:$actor})-[:PERFORMED]->(a)
RETURN DISTINCT c.id AS consent, c.purpose AS consent_purpose,
       a.id AS access, ac.name AS actor_match
ORDER BY c.id
"""


def check(db, actor, record, purpose, emergency=False):
    """Pre-execution gate: should this proposed access be allowed?

    An agent calls this *before* touching the record. Allow only if a
    consent path to this record exists with a matching purpose (and,
    when the actor has prior accesses, under that same consent).
    Emergency break-glass is allowed and marked for audit. Anything
    else is denied with the reason — including purpose drift, where a
    consent exists but for a different purpose.
    """
    if emergency:
        return {"decision": "allow_break_glass", "actor": actor,
                "record": record, "purpose": purpose,
                "reason": "emergency access; justified, audited after",
                "evidence": []}
    evidence = rows(db, CHECK_QUERY, {"actor": actor, "record": record})
    matching = [e for e in evidence if e["consent_purpose"] == purpose]
    actor_matching = [e for e in matching if e["actor_match"] == actor]
    if actor_matching:
        return {"decision": "allow", "actor": actor, "record": record,
                "purpose": purpose,
                "reason": "consent path with matching purpose",
                "evidence": actor_matching}
    if matching:
        return {"decision": "review", "actor": actor, "record": record,
                "purpose": purpose,
                "reason": "consent exists for this purpose, but this actor "
                          "has no access under it; human review",
                "evidence": matching}
    if evidence:
        return {"decision": "deny", "actor": actor, "record": record,
                "purpose": purpose,
                "reason": "purpose drift: consent exists only for "
                          + ", ".join(sorted({e["consent_purpose"]
                                              for e in evidence})),
                "evidence": evidence}
    return {"decision": "deny", "actor": actor, "record": record,
            "purpose": purpose,
            "reason": "no consent path to this record",
            "evidence": []}


def rows(db, query, params=None):
    return db.execute(query, params).data


def open_db(path):
    fresh = path == ":memory:" or not os.path.exists(path)
    db = relate.Database(path)
    if fresh or db.node_count() == 0:
        db.execute(SEED)
    return db


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default="./consentgraph.rl",
                    help="Relate store path (persistent) or :memory:")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("trace"); t.add_argument("access_id")
    b = sub.add_parser("blast"); b.add_argument("actor")
    w = sub.add_parser("withdraw"); w.add_argument("consent_id")
    sub.add_parser("orphans")
    sub.add_parser("drift")
    k = sub.add_parser("check", help="pre-execution gate for a proposed access")
    k.add_argument("--actor", required=True)
    k.add_argument("--record", required=True)
    k.add_argument("--purpose", required=True)
    k.add_argument("--emergency", action="store_true")
    args = ap.parse_args()
    db = open_db(args.db)
    if args.cmd == "trace":
        out = rows(db, QUERIES["trace"], {"id": args.access_id})
    elif args.cmd == "blast":
        out = rows(db, QUERIES["blast"], {"actor": args.actor})
    elif args.cmd == "withdraw":
        detail = rows(db, QUERIES["withdraw"], {"id": args.consent_id})
        stopped = [o for o in detail if o["would_stop"]]
        out = {"withdraw": args.consent_id, "accesses_affected": len(detail),
               "would_stop": len(stopped), "detail": detail}
    elif args.cmd == "check":
        out = check(db, args.actor, args.record, args.purpose, args.emergency)
    else:
        out = rows(db, QUERIES[args.cmd])
    print(json.dumps(out, indent=2, ensure_ascii=False))
    db.close()


if __name__ == "__main__":
    main()
