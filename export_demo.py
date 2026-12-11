#!/usr/bin/env python3
"""Export ConsentGraph demo data from a real Relate store into demo.html."""
import json
import re

import relate

from consentgraph import QUERIES, SEED


def key(props):
    return props.get("id") or props.get("name")


def main():
    db = relate.Database(":memory:")
    db.execute(SEED)
    nodes = [{"id": key(r["props"]), "label": r["labels"][0], "props": r["props"]}
             for r in db.execute(
                 "MATCH (n) RETURN labels(n) AS labels, properties(n) AS props").data]
    edges = [{"type": r["type"], "from": key(r["a"]), "to": key(r["b"])}
             for r in db.execute(
                 "MATCH (a)-[r]->(b) RETURN type(r) AS type, "
                 "properties(a) AS a, properties(b) AS b").data]

    def q(name, params=None):
        return db.execute(QUERIES[name], params).data

    results = {
        "trace_ACC-1": q("trace", {"id": "ACC-1"}),
        "blast_care-agent": q("blast", {"actor": "care-agent"}),
        "orphans": q("orphans"),
        "drift": q("drift"),
        "withdraw_CON-101": q("withdraw", {"id": "CON-101"}),
    }
    db.close()
    data = {"source": "exported from Relate store by export_demo.py",
            "seed": SEED.strip(), "nodes": nodes, "edges": edges,
            "results": results}
    with open("demo-data.json", "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    html = open("demo.html").read()
    blob = json.dumps(data, ensure_ascii=False)
    replacement = ("// EMBEDDED-DATA-START\nconst EMBEDDED = " + blob +
                   ";\n// EMBEDDED-DATA-END")
    html = re.sub(r"// EMBEDDED-DATA-START.*?// EMBEDDED-DATA-END",
                  lambda _: replacement, html, flags=re.S)
    open("demo.html", "w").write(html)
    print(f"nodes={len(nodes)} edges={len(edges)} results={list(results)}")


if __name__ == "__main__":
    main()
