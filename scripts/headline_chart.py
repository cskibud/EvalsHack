"""Headline chart for WRITEUP.md: spot vs ship accuracy for humans and each judge (all pairs).

  uv run scripts/headline_chart.py   # results/valkyrie-60/summary.csv -> results/valkyrie-60/headline.png
"""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
NAMES = {"humans (labelers)": "Humans (3 designers)", "kimi-k3.1-pro": "Kimi K3.1 Pro", "glm-5.4": "GLM 5.4"}
COLORS = {"humans (labelers)": "#6b7280", "kimi-k3.1-pro": "#2563eb", "glm-5.4": "#f97316"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", default=ROOT / "results/valkyrie-60/summary.csv", type=Path)
    ap.add_argument("--out", default=ROOT / "results/valkyrie-60/headline.png", type=Path)
    a = ap.parse_args()
    rows = {(r["model"], r["variant"]): r for r in csv.DictReader(a.summary.open()) if r["tier"] == "all"}
    groups = [("origin", "Which page did a designer make?"), ("ship", "Which page would you ship?")]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    w = 0.26
    for i, m in enumerate(NAMES):
        for g, (variant, _) in enumerate(groups):
            r = rows.get((m, variant))
            x = g + (i - 1) * w
            if not r:
                ax.text(x, 0.02, "not asked", ha="center", va="bottom", rotation=90, fontsize=9, color="#6b7280")
                continue
            acc, lo, hi = float(r["accuracy"]), float(r["accuracy_lo"]), float(r["accuracy_hi"])
            ax.bar(x, acc, w * 0.92, color=COLORS[m], label=NAMES[m] if g == 0 else None)
            ax.errorbar(x, acc, yerr=[[acc - lo], [hi - acc]], color="#111827", capsize=4, lw=1.2)
            ax.text(x, hi + 0.02, f"{acc:.0%}", ha="center", va="bottom", fontsize=11, fontweight="bold")
    ax.axhline(0.5, ls="--", color="#374151", lw=1)
    ax.text(1.45, 0.51, "chance", ha="right", va="bottom", fontsize=9, color="#374151")
    ax.set_xticks(range(len(groups)), [t for _, t in groups], fontsize=11)
    ax.set_ylim(0, 1.12)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1], ["0%", "25%", "50%", "75%", "100%"])
    ax.set_ylabel("Picked the designer's page")
    ax.set_title("Spot the designer, ship the slop", fontsize=14, fontweight="bold", loc="left")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, loc="upper right", ncol=3, fontsize=9, bbox_to_anchor=(1, 1.02))
    fig.text(0.01, 0.01, "59 pairs, both orders. Whiskers: 95% bootstrap CI over pairs.", fontsize=8, color="#6b7280")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(a.out, dpi=150)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
