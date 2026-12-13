#!/usr/bin/env python3
"""Pick the top N sites of an industry from its candidate pool.

candidates.csv  domain,brand,source   (pooled from public category rankings, see README)
tranco          the Tranco top-1M CSV (rank,domain); its list ID is recorded in selection.json

Rules
1. A candidate must be in the Tranco list (exact domain match).
2. One site per brand: the brand's best-ranked domain is kept (amazon.com, not amazon.de).
3. Sites are ordered by Tranco rank; the first N are kept.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--tranco", required=True, help="path to Tranco top-1m.csv")
    ap.add_argument("--tranco-id", default="", help="Tranco list ID, e.g. 'X5KNN'")
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    rank = {}
    with open(a.tranco, newline="") as f:
        for r, d in csv.reader(f):
            rank[d.strip().lower()] = int(r)

    with open(a.candidates, newline="") as f:
        cands = list(csv.DictReader(f))
    best: dict[str, dict] = {}
    missing = []
    for c in cands:
        d = c["domain"].strip().lower()
        if d not in rank:
            missing.append(d)
            continue
        c = {**c, "domain": d, "tranco_rank": rank[d]}
        b = c["brand"]
        if b not in best or c["tranco_rank"] < best[b]["tranco_rank"]:
            best[b] = c
    chosen = sorted(best.values(), key=lambda x: x["tranco_rank"])[: a.n]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["position", "domain", "brand", "tranco_rank", "source"])
        w.writeheader()
        for i, c in enumerate(chosen, 1):
            w.writerow({"position": i, "domain": c["domain"], "brand": c["brand"], "tranco_rank": c["tranco_rank"], "source": c["source"]})
    meta = {"tranco_list_id": a.tranco_id, "candidates": len(cands), "brands_ranked": len(best),
            "not_in_tranco": missing, "selected": len(chosen)}
    out.with_name("selection.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps({k: v for k, v in meta.items() if k != "not_in_tranco"}), f"not_in_tranco={len(missing)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
