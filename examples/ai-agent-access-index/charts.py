#!/usr/bin/env python3
"""Draw the standard chart set for one industry run.

Usage: python charts.py --run results/ecommerce --industry "Online stores" [--date 2026-12-20]
Reads sites.csv from the run folder, writes PNGs to <run>/charts/ and summary.json to <run>/.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_access.bots import AI_BOTS, KIND_LABELS  # noqa: E402

TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
KIND_COLOR = {"training": "#257de0", "search": "#f47230", "user": "#00b894"}
STATE_COLOR = {"blocked": "#1757ac", "partial": "#84b9f3", "allowed": "#eeeeee", "unknown": "#ffffff"}
OUTCOME_COLOR = {"ok": "#0aac23", "empty": "#9dc8f7", "challenge": "#fbb315", "blocked": "#dc3c3d", "error": "#b3b3b3"}
OUTCOME_LABEL = {"ok": "Got the page", "empty": "Empty page (JS shell)", "challenge": "Bot challenge", "blocked": "Blocked (403/429)", "error": "Error or timeout"}
VENDOR_LABEL = {"HUMAN": "HUMAN (PerimeterX)", "AWS": "AWS WAF"}
SOURCE = "Source: ScrapingAnt AI Agent Access Index"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10.5, "axes.edgecolor": GRID, "axes.labelcolor": TEXT2,
    "xtick.color": TEXT2, "ytick.color": TEXT, "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 100, "savefig.dpi": 150, "savefig.bbox": "tight",
})


def _footer(fig, note: str):
    fig.text(0.0, -0.02, f"{SOURCE} · {note}", fontsize=8.5, color=TEXT2, ha="left", va="top", transform=fig.transFigure)


def _title(ax, title: str, sub: str):
    ax.set_title(title, loc="left", fontsize=14, fontweight="bold", color=TEXT, pad=26)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=10, color=TEXT2, va="bottom")


def load(run: Path) -> list[dict]:
    with open(run / "sites.csv", newline="") as f:
        return list(csv.DictReader(f))


def pct(n, d):
    return 100.0 * n / d if d else 0.0


def known(rows):
    return [r for r in rows if r["robots_basis"] != "unavailable"]


def chart_bots(rows, out, industry, note):
    total = len(rows)
    rows = known(rows)
    n = len(rows)
    order = []
    for kind in ("training", "search", "user"):
        bots = [(t, v) for t, v, k in AI_BOTS if k == kind]
        bots.sort(key=lambda b: -sum(r[f"robots_{b[0]}"] == "blocked" for r in rows))
        order += [(t, v, kind) for t, v in bots]
    fig, ax = plt.subplots(figsize=(9, 7.2))
    y = list(range(len(order)))[::-1]
    for yi, (t, v, k) in zip(y, order):
        b = pct(sum(r[f"robots_{t}"] == "blocked" for r in rows), n)
        p = pct(sum(r[f"robots_{t}"] == "partial" for r in rows), n)
        ax.barh(yi, b, color=KIND_COLOR[k], height=0.62)
        ax.barh(yi, p, left=b, color=KIND_COLOR[k], alpha=0.35, height=0.62, edgecolor="white", linewidth=2)
        ax.text(b + p + 1, yi, f"{b:.0f}%", va="center", fontsize=9.5, color=TEXT)
    ax.set_yticks(y, [f"{t}  ({v})" for t, v, _ in order])
    ax.set_xlim(0, 100)
    ax.xaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)
    ax.set_xlabel("% of sites whose robots.txt disallows the whole site (solid) or some paths (light)")
    handles = [Patch(color=KIND_COLOR[k], label=KIND_LABELS[k]) for k in KIND_COLOR]
    ax.legend(handles=handles, loc="lower right", frameon=False)
    sub = "robots.txt rules per AI user agent" + (f" ({n} of {total} sites whose robots.txt we could read)" if n < total else "")
    _title(ax, f"Which AI bots do the top {total} {industry} block?", sub)
    _footer(fig, note)
    fig.savefig(out / "ai_bots_blocked.png")
    plt.close(fig)


def chart_matrix(rows, out, industry, note):
    tokens = [t for t, _, _ in AI_BOTS]
    n = len(rows)
    fig, ax = plt.subplots(figsize=(9, max(6, 0.16 * n + 2)))
    for i, r in enumerate(rows):
        for j, t in enumerate(tokens):
            st = r[f"robots_{t}"]
            ax.add_patch(plt.Rectangle((j, n - 1 - i), 0.92, 0.85, facecolor=STATE_COLOR[st],
                                       edgecolor="#cccccc" if st == "unknown" else "none", hatch="///" if st == "unknown" else None))
    ax.set_xlim(0, len(tokens))
    ax.set_ylim(0, n)
    ax.set_xticks([j + 0.46 for j in range(len(tokens))], tokens, rotation=60, ha="left", rotation_mode="anchor", fontsize=8.5)
    ax.set_yticks([n - 1 - i + 0.42 for i in range(n)], [f"{r['position']}. {r['domain']}" for r in rows], fontsize=7)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.xaxis.tick_top()
    handles = [Patch(color=STATE_COLOR[s], label=lbl) for s, lbl in
               (("blocked", "Whole site disallowed"), ("partial", "Some paths disallowed"), ("allowed", "Not restricted"))]
    handles.append(Patch(facecolor="white", edgecolor="#cccccc", hatch="///", label="robots.txt not readable"))
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0, -0.005), ncol=4, frameon=False, fontsize=8.5)
    ax.set_title(f"robots.txt rules for AI bots, top {n} {industry}", loc="left", fontsize=14, fontweight="bold", pad=90)
    _footer(fig, note)
    fig.savefig(out / "robots_matrix.png")
    plt.close(fig)


def chart_access(rows, out, industry, note):
    clients = [("home_chrome_outcome", "HTTP client, Chrome user agent"),
               ("home_research_outcome", "HTTP client, declared bot user agent"),
               ("home_browser_outcome", "Headless Chrome")]
    clients = [c for c in clients if any(r[c[0]] not in ("", "skipped") for r in rows)]
    fig, ax = plt.subplots(figsize=(9, 1.2 + 0.9 * len(clients)))
    n = len(rows)
    for i, (col, label) in enumerate(clients):
        left = 0
        yi = len(clients) - 1 - i
        for o in ("ok", "empty", "challenge", "blocked", "error"):
            v = pct(sum(r[col] == o for r in rows), n)
            ax.barh(yi, v, left=left, color=OUTCOME_COLOR[o], height=0.6, edgecolor="white", linewidth=2)
            if v >= 6:
                ax.text(left + v / 2, yi, f"{v:.0f}%", ha="center", va="center", fontsize=9.5,
                        color="white" if o in ("ok", "blocked") else TEXT)
            left += v
    ax.set_yticks(range(len(clients)), [c[1] for c in clients][::-1])
    ax.set_xlim(0, 100)
    ax.set_xticks([])
    for s in ("bottom", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
    handles = [Patch(color=OUTCOME_COLOR[o], label=OUTCOME_LABEL[o]) for o in OUTCOME_COLOR]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0, -0.02), ncol=5, frameon=False, fontsize=8.5)
    _title(ax, f"What an AI agent gets from the top {n} {industry} homepages", "One request per client from a cloud data-center IP")
    _footer(fig, note)
    fig.savefig(out / "access_outcomes.png")
    plt.close(fig)


def chart_vendors(rows, out, industry, note):
    n = len(rows)
    c = Counter()
    edge_only = none = 0
    for r in rows:
        bots = r["bot_vendor"].split()
        for v in bots:
            c[v] += 1
        if not bots and r["edge_vendor"].strip():
            edge_only += 1
        if not bots and not r["edge_vendor"].strip():
            none += 1
    items = c.most_common()
    labels = [VENDOR_LABEL.get(k, k) for k, _ in items] + ["CDN or WAF only, no bot product seen", "Nothing visible"]
    vals = [pct(v, n) for _, v in items] + [pct(edge_only, n), pct(none, n)]
    fig, ax = plt.subplots(figsize=(9, 0.5 * len(labels) + 1.6))
    y = list(range(len(labels)))[::-1]
    colors = ["#257de0"] * len(items) + ["#9dc8f7", "#d9d9d9"]
    ax.barh(y, vals, color=colors, height=0.6)
    for yi, v in zip(y, vals):
        ax.text(v + 1, yi, f"{v:.0f}%", va="center", fontsize=9.5)
    ax.set_yticks(y, labels)
    ax.set_xlim(0, max(vals + [10]) * 1.15)
    ax.xaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)
    ax.set_xlabel("% of sites (a site can show more than one vendor)")
    _title(ax, f"Anti-bot vendors in front of the top {n} {industry}", "Detected from response headers, cookies and challenge pages")
    _footer(fig, note)
    fig.savefig(out / "bot_vendors.png")
    plt.close(fig)


def chart_js(rows, out, industry, note):
    cats = [("static", "Content in raw HTML", "#257de0"), ("partial", "Partly rendered by JavaScript", "#84b9f3"),
            ("js-required", "Needs JavaScript", "#f47230"), ("unknown", "Could not compare", "#d9d9d9")]
    n = len(rows)
    vals = [pct(sum(r["js_dependence"] == k for r in rows), n) for k, _, _ in cats]
    fig, ax = plt.subplots(figsize=(9, 2.8))
    fig.subplots_adjust(bottom=0.3)  # room for the legend above the source footer
    left = 0
    for (k, lbl, col), v in zip(cats, vals):
        ax.barh(0, v, left=left, color=col, height=0.55, edgecolor="white", linewidth=2)
        if v >= 7:
            ax.text(left + v / 2, 0, f"{v:.0f}%", ha="center", va="center", color="white" if k in ("static", "js-required") else TEXT)
        left += v
    ax.set_xlim(0, 100)
    ax.axis("off")
    ax.legend(handles=[Patch(color=c, label=l) for _, l, c in cats], loc="upper left", bbox_to_anchor=(0, -0.02), ncol=4, frameon=False, fontsize=9)
    _title(ax, f"How much of the homepage needs JavaScript, top {n} {industry}", "Words in raw HTML vs words after headless Chrome renders the page")
    _footer(fig, note)
    fig.savefig(out / "js_dependence.png")
    plt.close(fig)


def openness(r) -> float:
    tokens = [t for t, _, _ in AI_BOTS]
    return 100.0 * sum(r[f"robots_{t}"] != "blocked" for t in tokens) / len(tokens)


def access_score(r) -> float:
    if r["home_chrome_outcome"] == "ok" and r["home_research_outcome"] == "ok":
        return 100
    if r["home_chrome_outcome"] == "ok":
        return 66
    if r["home_browser_outcome"] == "ok":
        return 33
    return 0  # includes empty shells that headless Chrome could not render either


def chart_quadrant(rows, out, industry, note):
    import random
    rows = known(rows)
    rnd = random.Random(7)
    fig, ax = plt.subplots(figsize=(9, 7))
    xs = [openness(r) for r in rows]
    ys = [access_score(r) for r in rows]
    jx = [x + rnd.uniform(-1.2, 1.2) for x in xs]
    jy = [y + rnd.uniform(-6, 6) for y in ys]
    ax.scatter(jx, jy, s=46, color="#257de0", edgecolor="white", linewidth=1.2, zorder=3)
    for r, x, y in zip(rows, jx, jy):
        if int(r["position"]) <= 12:
            ax.annotate(r["domain"], (x, y), xytext=(5, 4), textcoords="offset points", fontsize=8, color=TEXT)
    ax.axvline(50, color=GRID, lw=1.5, zorder=1)
    ax.axhline(50, color=GRID, lw=1.5, zorder=1)
    ax.set_xlim(-5, 105)
    ax.set_ylim(-15, 115)
    ax.set_yticks([0, 33, 66, 100], ["Nothing worked", "Only headless\nChrome", "Plain HTTP,\nChrome UA", "Plain HTTP,\nany UA"])
    ax.set_xlabel("Policy: share of the 16 AI bots robots.txt lets in (%)")
    for (x, y, t) in ((2, 110, "Says no, lets you in"), (98, 110, "Open"), (2, -12, "Closed"), (98, -12, "Says yes, blocks at the edge")):
        ax.text(x, y, t, ha="left" if x < 50 else "right", fontsize=10, color=TEXT2, fontweight="bold")
    counts = Counter(("open" if x >= 50 else "closed-policy", "access" if y >= 50 else "no-access") for x, y in zip(xs, ys))
    _title(ax, f"Policy vs reality for the top {industry}", "robots.txt openness to AI bots vs what a plain client actually got (points jittered)")
    _footer(fig, note)
    fig.savefig(out / "policy_vs_access.png")
    plt.close(fig)
    return {f"{a}|{b}": v for (a, b), v in counts.items()}


def chart_readiness(rows, out, industry, note):
    n = len(rows)
    items = [
        ("Sitemap listed or at /sitemap.xml", sum(r["sitemap"] == "yes" for r in rows)),
        ("Structured data (JSON-LD) on homepage", sum(bool(r["jsonld_types"].strip()) for r in rows)),
        ("Developer portal found", sum(bool(r["developer_portal_hint"].strip()) for r in rows)),
        ("Content-Signal line in robots.txt", sum(bool(r["content_signal"].strip()) for r in rows)),
        ("llms.txt", sum(r["llms_txt"] == "True" for r in rows)),
    ]
    fig, ax = plt.subplots(figsize=(9, 3.4))
    y = list(range(len(items)))[::-1]
    vals = [pct(v, n) for _, v in items]
    ax.barh(y, vals, color="#00b894", height=0.6)
    for yi, v in zip(y, vals):
        ax.text(v + 1, yi, f"{v:.0f}%", va="center", fontsize=9.5)
    ax.set_yticks(y, [i[0] for i in items])
    ax.set_xlim(0, 110)
    ax.xaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)
    ax.set_xlabel("% of sites")
    _title(ax, f"Machine-readable entry points, top {n} {industry}", "What an agent can use without parsing the page")
    _footer(fig, note)
    fig.savefig(out / "agent_readiness.png")
    plt.close(fig)


def summary(rows, quad) -> dict:
    n = len(rows)
    tokens = [t for t, _, _ in AI_BOTS]
    kr = known(rows)
    k = len(kr)
    s = {
        "sites": n,
        "robots_readable": k,
        "blocked_pct_by_bot": {t: round(pct(sum(r[f"robots_{t}"] == "blocked" for r in kr), k), 1) for t in tokens},
        "sites_blocking_any_ai_bot_pct": round(pct(sum(int(r["ai_bots_blocked"]) > 0 for r in kr), k), 1),
        "sites_blocking_all_ai_bots_pct": round(pct(sum(int(r["ai_bots_blocked"]) == len(tokens) for r in kr), k), 1),
        "median_ai_bots_blocked": sorted(int(r["ai_bots_blocked"]) for r in kr)[k // 2] if k else 0,
        "outcomes": {c: dict(Counter(r[c] for r in rows)) for c in ("home_chrome_outcome", "home_research_outcome", "home_browser_outcome")},
        "bot_vendor_sites": dict(Counter(v for r in rows for v in r["bot_vendor"].split())),
        "js_dependence": dict(Counter(r["js_dependence"] for r in rows)),
        "llms_txt_pct": round(pct(sum(r["llms_txt"] == "True" for r in rows), n), 1),
        "sitemap_pct": round(pct(sum(r["sitemap"] == "yes" for r in rows), n), 1),
        "sitemap_unknown": sum(r["sitemap"] == "unknown" for r in rows),
        "robots_basis": dict(Counter(r["robots_basis"] for r in rows)),
        "robots_via": dict(Counter(r.get("robots_via", "") for r in rows)),
        "quadrants": quad,
    }
    return s


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--industry", required=True, help='plural noun phrase, e.g. "online stores"')
    ap.add_argument("--date", default="")
    a = ap.parse_args()
    run = Path(a.run)
    rows = load(run)
    out = run / "charts"
    out.mkdir(exist_ok=True)
    note = f"measured {a.date}" if a.date else "data and code: github.com/ScrapingAnt/scrapingant-examples"
    chart_bots(rows, out, a.industry, note)
    chart_matrix(rows, out, a.industry, note)
    chart_access(rows, out, a.industry, note)
    chart_vendors(rows, out, a.industry, note)
    chart_js(rows, out, a.industry, note)
    quad = chart_quadrant(rows, out, a.industry, note)
    chart_readiness(rows, out, a.industry, note)
    from cover import chart_cover  # cover imports charts, so import here
    chart_cover(rows, out, a.industry, a.date, run)
    (run / "summary.json").write_text(json.dumps(summary(rows, quad), indent=1))
    print(json.dumps(summary(rows, quad))[:600])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
