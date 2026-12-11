# Devpost submission draft (medical variant) — Relate by Neo4j Hackathon

## Title
ConsentGraph — Who consented to this access?

## Tagline
An AI care agent shared a patient's visit summary at 3:12 AM. ConsentGraph shows which consent allowed it, what else the agent can reach, which accesses had no consent at all — and exactly what stops if the patient withdraws. One graph traversal each.

## Inspiration
Not a memory graph — a consent graph. Hospitals are deploying AI agents that read records, share summaries, and file claims under consents patients signed months ago. Consent forms are lists; access logs are lists. Neither can answer the questions a patient actually asks: *who consented to this access, for what purpose? If I withdraw, what stops — and what breaks? Was anything accessed with no consent at all?* Those are relationship questions, so I modeled consent itself as a graph. This governs consent and access only; it makes no clinical decision, and every record here is synthetic.

## What it does
`Patient -CONSENTED-> Consent -ALLOWS-> Access -USES-> System -TOUCHES-> DataRecord`, with `Actor -PERFORMED-> Access`, governed by `Policy`. Five questions:
- `trace ACC-1` — which consent, which purpose, which policy allowed this 3:12 AM share.
- `blast care-agent` — every record this agent can reach, and via which accesses.
- `orphans` — high-risk accesses with no consent path **and** no emergency break-glass justification. The demo seeds one research export that a consent list cannot show you, because it is found by absence — and one legitimate ER break-glass access that is correctly *not* flagged.
- `drift` — accesses whose purpose exceeds their consent: imaging consented for treatment, reused for research.
- `withdraw CON-101` — counterfactual: withdrawing this consent stops exactly 2 accesses, neither with a fallback consent, counted before the patient decides, with nothing mutated. Withdrawal is a right; ConsentGraph makes its cost visible first.
- `check` — the same graph as a pre-execution gate: an agent asks before touching a record and gets allow / review / deny with the consent path as evidence. Run against the seed, the unconsented research export is denied for purpose drift before it happens.

## How we built it
Python + Relate embedded (`pip install relate-db`), persistent store `./consentgraph.rl` so judges can inspect the graph after the demo. The visual demo (`demo.html`) runs the real Relate WASM engine (`@relate/relate-wasm` 1.6.0, vendored in `wasm/`) in the browser tab and executes the same seed and queries live; opened via file:// it falls back to results exported from a real Relate store by `export_demo.py`, and the on-page badge says which mode is active. No server, no signup, no API keys, no CDN. All seed data is synthetic — no real patient data anywhere.

## How we use Relate, and why
Consent data is exactly what you do not want leaving the hospital or the patient's device, so an embedded graph next to the agent is the right shape — no cloud database of who consented to what. The core queries are traversals a relational schema would need recursive joins for (blast radius, withdrawal impact, absence-of-path with a break-glass exception, purpose mismatch), and Cypher states them directly. Persistent mode, so the graph survives for inspection and audit.

## Challenges
Relate is new; I verified the Python API surface against the installed package. The harder design problem was honesty: emergency break-glass access is legitimate without consent, so a naive orphan query would flag the ER. The graph models justification as an edge, so the alarm means something.

## Accomplishments
A working consent-governance loop, not a dashboard: trace → find the unconsented export and the purpose drift → count the cost of withdrawing → decide. Paired numbers from the seed: 1 unconsented high-risk access found, 1 purpose drift found, 1 legitimate break-glass correctly excluded; withdrawing CON-101 stops 2 of 2 dependent accesses, 0 with an alternative consent — yet the record stays reachable through the unconsented path, which withdrawal alone cannot close. The graph shows that too.

## What's next
Live ingestion from EHR audit logs (FHIR AuditEvent / Provenance), consent expiry and scope as graph edges, and a minimal-cut query: the smallest set of withdrawals that cuts an actor off from a record.

## Built with
Python, Relate by Neo4j (embedded, Cypher). AI coding assistance used; disclosed per rules. Concept informed by the author's prior agent-governance work; code is new for this contest, synthetic data only, no clinical functionality.

## Video script (≤2 min, screen: demo.html via `./run_demo.sh`)
0:00 **Withdraw screen first** (open demo.html#revoke). "An AI agent
shared a patient's summary at 3:12 AM. Who consented to that — and what
stops if she withdraws? Two stop, zero alternatives. And the record is
still reachable through an export nobody consented to." Point at the red
consent, the dashed cuts, and the amber ACC-7 that stays lit.
0:15 Overview. "ConsentGraph. Not a memory graph — a consent graph.
One patient, four consents, eight accesses. One plus one plus one:
one access with no consent, one purpose drift, one ER break-glass that
must not be flagged." Point at the green live-WASM badge: "the real
Relate engine is running in this tab."
0:35 Click **1 · Trace ACC-1** — "Aya consented, for treatment, and it
was used for treatment. One traversal, not a log grep."
0:50 Click **2 · Blast radius** — "care-agent reaches the visit summary
through 3 accesses — including one nobody consented to."
1:05 Click **3 · Orphans** — "ACC-7: no consent path. ACC-6: consent for
treatment, reused for research. ACC-8: the ER read an unconscious
patient's allergy record — justified, audited, correctly not flagged.
A naive alarm would cry wolf on the ER. This one doesn't."
1:35 Terminal: `python consentgraph.py check --actor care-agent
--record "visit summary" --purpose research` — "deny. The same graph is
a gate the agent calls before it touches the record. The export that
happened in the seed would not happen through the gate."
1:55 README + repo, topic `relate`. "Synthetic data only. It governs
consent and access; it makes no clinical decision."
