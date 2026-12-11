# ConsentGraph — Who consented to this access?

**Not a memory graph. A consent graph.**

AI agents in healthcare read records, share summaries, and file claims
under consents patients signed months ago. ConsentGraph models consent
itself as a graph in **Relate by Neo4j** (embedded), so the questions a
patient actually asks become one traversal each. In the seed graph:
**1** access with no consent path, **1** purpose drift (treatment consent
reused for research), **1** legitimate ER break-glass access that must
*not* be flagged — a consent list shows none of the three.

- `trace ACC-1` — which consent, purpose, and policy allowed this access?
- `blast care-agent` — which records can this actor reach?
- `orphans` — high-risk accesses with no consent path and no emergency
  break-glass justification (found by absence).
- `drift` — accesses whose purpose exceeds their consent.
- `withdraw CON-101` — counterfactual: what stops if the patient
  withdraws this consent? (2 stop, 0 alternatives; nothing is mutated)
- `check` — the pre-execution gate an agent calls *before* touching a
  record: allow / review / deny, with the consent path as evidence.
  The unconsented research export in the seed would have been denied.

**Synthetic data only. No real patient data. No clinical decisions** —
this governs consent and access, nothing else.

## Run it (one command)

```bash
./run_demo.sh   # installs relate-db if needed, prints orphans, serves demo
# then open http://localhost:8765/demo.html
```

Or the CLI directly:

```bash
pip install relate-db
python consentgraph.py trace ACC-1
python consentgraph.py orphans
python consentgraph.py drift
python consentgraph.py withdraw CON-101
python consentgraph.py check --actor care-agent \
  --record "visit summary" --purpose research   # -> deny (purpose drift)
python test_consentgraph.py                     # 4 tests
```

The store persists at `./consentgraph.rl` for inspection.

## Visual demo

```bash
python3 -m http.server 8765   # then open http://localhost:8765/demo.html
```

Served over http, the real Relate WASM engine (`@relate/relate-wasm`
1.6.0, vendored in `wasm/`, Apache-2.0) runs the same seed and queries
live in the tab; the badge says so. Opened via file://, it falls back
to results exported from a real Relate store by `export_demo.py`.

## How Relate is used, and why

Consent data should not leave the hospital or the patient's device, so
an embedded graph next to the agent is the right shape. Blast radius,
withdrawal impact, absence-of-path with a break-glass exception, and
purpose mismatch are traversals Cypher states directly. Persistent
mode, so the graph survives for audit.

AI coding assistance was used and is disclosed per contest rules.
