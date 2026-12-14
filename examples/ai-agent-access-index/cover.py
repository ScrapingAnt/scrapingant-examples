"""Blog cover (1200x630) for one industry run of the AI Agent Access Index.

The 10x10 grid is the 100 sites, coloured by what headless Chrome got from each homepage.
Usage: python cover.py --run results/ecommerce/2026-12-13 --industry "online stores"
"""
from __future__ import annotations

import argparse
import textwrap
from datetime import date
from pathlib import Path


W, H = 1200, 630
BG, FG, MUTED, ACCENT, SERIES = "#0f2740", "#ffffff", "#9fb3c8", "#fbb315", "#7cc4ff"
ORDER = [("ok", "Loaded"), ("empty", "Empty"), ("challenge", "Challenge"), ("blocked", "Blocked"), ("error", "Error")]


def px(size: float) -> float:
    """Font size in points for a size in pixels at dpi 100."""
    return size * 0.72


def cover_numbers(rows: list[dict]) -> dict:
    kr = [r for r in rows if r["robots_basis"] != "unavailable"]  # same rule as charts.known
    outcomes = {k: sum(r["home_browser_outcome"] == k for r in rows) for k, _ in ORDER}
    blocking = sum(int(r["ai_bots_blocked"]) > 0 for r in kr)
    return {
        "sites": len(rows),
        "robots_readable": len(kr),
        "robots_block_any_pct": round(100.0 * blocking / len(kr)) if kr else 0,
        "outcomes": outcomes,
    }


def month_label(run: Path, measured: str) -> str:
    try:
        d = date.fromisoformat(measured or run.name)
    except ValueError:
        return ""
    return d.strftime("%b %Y")


def chart_cover(rows: list[dict], out: Path, industry: str, measured: str = "", run: Path | None = None) -> dict:
    from charts import OUTCOME_COLOR, plt  # matplotlib only here, so the offline tests need no packages

    nums = cover_numbers(rows)
    n = nums["sites"]
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    fig.patch.set_facecolor(BG)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), W, 8, color=ACCENT))

    ax.text(64, 62, "SCRAPINGANT  ·  AI AGENT ACCESS INDEX", fontsize=px(16), color=MUTED, fontweight="bold", va="center")
    ax.text(64, 96, f"How open are the top {n}", fontsize=px(40), color=FG, fontweight="bold", va="top")
    ax.text(64, 148, textwrap.shorten(industry, width=24, placeholder="…"), fontsize=px(40), color=SERIES, fontweight="bold", va="top")
    ax.text(64, 200, "to AI agents?", fontsize=px(40), color=FG, fontweight="bold", va="top")

    loaded = nums["outcomes"]["ok"]
    stats = [
        (f"{nums['robots_block_any_pct']}%", "block any AI bot\nin robots.txt", FG),
        (f"{loaded} of {n}", "homepages loaded\nin headless Chrome", OUTCOME_COLOR["ok"]),
    ]
    for i, (big, small, col) in enumerate(stats):
        x = 64 + i * 290
        ax.text(x, 300, big, fontsize=px(54), color=col, fontweight="bold", va="top")
        ax.text(x, 374, small, fontsize=px(19), color=MUTED, va="top", linespacing=1.3)
    if nums["robots_block_any_pct"] < 50 and loaded < n / 2:  # the line only holds when both are true
        ax.text(64, 478, "robots.txt says come in. The edge often says no.", fontsize=px(21), color=FG, va="center")

    month = month_label(run or out, measured)
    foot = f"From a cloud data-center IP  ·  robots.txt share of {nums['robots_readable']} readable files"
    ax.text(64, 566, foot + (f"  ·  {month}" if month else ""), fontsize=px(14), color=MUTED, va="center")

    cell, gap = 32, 5
    x0, y0 = W - 64 - (10 * cell + 9 * gap), 96
    seq = [k for k, _ in ORDER for _ in range(nums["outcomes"][k])]
    for i, k in enumerate(seq[:100]):
        r, c = divmod(i, 10)
        ax.add_patch(plt.Rectangle((x0 + c * (cell + gap), y0 + r * (cell + gap)), cell, cell, color=OUTCOME_COLOR[k], lw=0))
    lx, ly = x0, y0 + 10 * (cell + gap) + 22
    for k, label in ORDER:
        v = nums["outcomes"][k]
        if not v:
            continue
        ax.add_patch(plt.Rectangle((lx, ly - 7), 14, 14, color=OUTCOME_COLOR[k], lw=0))
        t = ax.text(lx + 20, ly, f"{label} {v}", fontsize=px(15), color=FG, va="center")
        fig.canvas.draw()
        lx = t.get_window_extent().x1 + 16
        if lx > W - 150:
            lx, ly = x0, ly + 28
    ax.text(x0, ly + 32, "Each square is one site's homepage", fontsize=px(14), color=MUTED, va="center")

    path = out / "cover.png"
    with plt.rc_context({"savefig.bbox": "standard"}):
        fig.savefig(path, dpi=100, facecolor=BG)
    plt.close(fig)
    return nums


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--industry", required=True, help='plural noun phrase, e.g. "online stores"')
    ap.add_argument("--date", default="")
    a = ap.parse_args()
    run = Path(a.run)
    out = run / "charts"
    out.mkdir(exist_ok=True)
    from charts import load

    print(chart_cover(load(run), out, a.industry, a.date, run))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
