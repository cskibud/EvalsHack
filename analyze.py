"""Score trial records into the results table and chart.

Reads results/raw/*.jsonl (contract 4), optional labels.csv (+ labeling/key.csv for the human
baseline) and writes:
  results/summary.csv   every metric with its 95% bootstrap CI, per model x variant x tier
  results/summary.md    the table for the write-up
  results/accuracy.png  accuracy by model, clear vs subtle (or all pairs without labels), 50% line

  uv run analyze.py                  # real runs only
  uv run analyze.py --include-mock   # also records written by run_eval.py --mock

Metrics (per model x variant; a malformed answer is a wrong answer):
  accuracy              share of trials choosing the designer page (50% = chance)
  order_consistent_acc  share of pairs answered correctly in BOTH orders
  position_bias_A       share of valid answers choosing A, regardless of content
  ai_preference         ship variant: share of valid answers choosing the AI page
  brier                 mean (confidence - correct)^2 over valid answers that gave a confidence
  malformed_rate        share of trials with no parsable answer
CIs: 1,000 bootstrap resamples over pairs (both orders of a pair stay together), seed 0.

Tiers come from labels.csv `gap`: a pair is "none" if most labelers said none, "clear" if every
labeler said clear, otherwise "subtle". Pairs whose tier is "none" are dropped from every row
(designers saw no design gap) unless --keep-none is passed.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from grader import grade  # noqa: E402

RESULTS = ROOT / "results"
N_BOOT = 1000
SEED = 0
TIERS = ("clear", "subtle")


# ---------------------------------------------------------------------------------------------- load

def load_trials(raw_dir: Path, include_mock: bool) -> list[dict]:
    out, seen = [], set()
    for f in sorted(raw_dir.glob("*.jsonl")):
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except ValueError:
                print(f"warning: {f.name}:{n} is not JSON, skipped")
                continue
            if r.get("mock") and not include_mock:
                continue
            key = (r["pair_id"], r["model"], r["variant"], r.get("order") or r["designer_side"])
            if key in seen:  # a resumed run or a Valkyrie export may repeat a trial: keep the first
                continue
            seen.add(key)
            # re-grade from the raw text so every source (local runner, Valkyrie export) is scored
            # by the same grader version
            if "raw" in r:
                r.update(grade(r["raw"], r["designer_side"]))
            r["chose_a"] = r["choice"] == "A" if r["valid"] else None
            r["chose_ai"] = r["choice"] != r["designer_side"] if r["valid"] else None
            out.append(r)
    return out


def load_tiers(labels_path: Path) -> dict[str, str]:
    if not labels_path.exists():
        return {}
    gaps = defaultdict(list)
    with labels_path.open(newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            g = (r.get("gap") or "").strip().lower()
            if r.get("pair_id") and g in ("clear", "subtle", "none"):
                gaps[r["pair_id"].strip()].append(g)
    tiers = {}
    for pid, gs in gaps.items():
        c = Counter(gs)
        if c["none"] > len(gs) / 2:
            tiers[pid] = "none"
        elif c["clear"] == len(gs):
            tiers[pid] = "clear"
        else:
            tiers[pid] = "subtle"
    return tiers


def human_baseline(labels_path: Path, key_path: Path) -> list[dict]:
    """Labelers' accuracy at picking the designer page, from the blind labelling sheet."""
    if not (labels_path.exists() and key_path.exists()):
        return []
    with key_path.open(newline="", encoding="utf-8-sig") as f:
        key = {r["pair_id"].strip(): r["designer_side"].strip().upper() for r in csv.DictReader(f)}
    rows = []
    with labels_path.open(newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            pid, pick = (r.get("pair_id") or "").strip(), (r.get("designer_pick") or "").strip().upper()
            if pid in key and pick in ("A", "B"):
                rows.append({"pair_id": pid, "labeler": (r.get("labeler") or "?").strip(),
                             "correct": pick == key[pid]})
    return rows


# ---------------------------------------------------------------------------------------------- metrics

def _mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else None


def accuracy(ts):
    return _mean(t["correct"] for t in ts)


def order_consistent_accuracy(ts):
    by_pair = defaultdict(dict)
    for t in ts:
        by_pair[t["pair_id"]][t["designer_side"]] = t["correct"]
    return _mean(all(d.values()) for d in by_pair.values() if len(d) == 2)


def position_bias(ts):
    return _mean(t["chose_a"] for t in ts if t["valid"])


def ai_preference(ts):
    return _mean(t["chose_ai"] for t in ts if t["valid"])


def brier(ts):
    return _mean((t["confidence"] - float(t["correct"])) ** 2
                 for t in ts if t["valid"] and t.get("confidence") is not None)


def malformed_rate(ts):
    return _mean(not t["valid"] for t in ts)


METRICS = {
    "accuracy": accuracy,
    "order_consistent_acc": order_consistent_accuracy,
    "position_bias_A": position_bias,
    "ai_preference": ai_preference,
    "brier": brier,
    "malformed_rate": malformed_rate,
}


def bootstrap_ci(ts, fn, rng: random.Random, n_boot: int = N_BOOT):
    by_pair = defaultdict(list)
    for t in ts:
        by_pair[t["pair_id"]].append(t)
    groups = list(by_pair.values())
    if len(groups) < 2:
        return None, None
    stats = []
    for _ in range(n_boot):
        sample = [t for _ in groups for t in rng.choice(groups)]
        s = fn(sample)
        if s is not None:
            stats.append(s)
    if not stats:
        return None, None
    stats.sort()
    lo = stats[int(0.025 * (len(stats) - 1))]
    hi = stats[int(round(0.975 * (len(stats) - 1)))]
    return lo, hi


def summarize(trials, tiers, keep_none=False, n_boot=N_BOOT):
    rng = random.Random(SEED)
    if tiers and not keep_none:
        trials = [t for t in trials if tiers.get(t["pair_id"]) != "none"]
    groups = defaultdict(list)
    for t in trials:
        groups[(t["model"], t["variant"], "all")].append(t)
        tier = tiers.get(t["pair_id"])
        if tier:
            groups[(t["model"], t["variant"], tier)].append(t)
    rows = []
    for (model, variant, tier), ts in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2] != "all", kv[0][2])):
        row = {"model": model, "variant": variant, "tier": tier,
               "n_pairs": len({t["pair_id"] for t in ts}), "n_trials": len(ts),
               "n_malformed": sum(not t["valid"] for t in ts)}
        for name, fn in METRICS.items():
            if name == "ai_preference" and variant != "ship":
                row[name] = row[f"{name}_lo"] = row[f"{name}_hi"] = None
                continue
            row[name] = fn(ts)
            row[f"{name}_lo"], row[f"{name}_hi"] = bootstrap_ci(ts, fn, rng, n_boot)
        rows.append(row)
    return rows


def human_rows(hb, tiers, keep_none=False, designers=frozenset()):
    """Human accuracy rows. Tier "all labelled" covers every labelled pair, including those later
    dropped as gap=none, so filtering cannot inflate the human score; "all" and the tier rows use
    the same kept pairs as the model rows. With `designers`, designer and non-designer labelers
    get separate rows."""
    if not hb:
        return []
    rng = random.Random(SEED)
    if designers:
        groups = {"humans (designers)": [h for h in hb if h["labeler"].lower() in designers],
                  "humans (non-designers)": [h for h in hb if h["labeler"].lower() not in designers]}
    else:
        groups = {"humans (labelers)": hb}
    out = []
    for name, everyone in groups.items():
        kept = everyone if (keep_none or not tiers) else [h for h in everyone if tiers.get(h["pair_id"]) != "none"]
        slices = [("all labelled", everyone)] if tiers and not keep_none else []
        slices += [("all", kept)] + [(t, [h for h in kept if tiers.get(h["pair_id"]) == t]) for t in TIERS]
        for tier, hs in slices:
            if not hs:
                continue
            lo, hi = bootstrap_ci(hs, accuracy, rng)
            out.append({"model": name, "variant": "origin", "tier": tier,
                        "n_pairs": len({h["pair_id"] for h in hs}), "n_trials": len(hs), "n_malformed": 0,
                        "accuracy": accuracy(hs), "accuracy_lo": lo, "accuracy_hi": hi})
    return out


# ---------------------------------------------------------------------------------------------- output

COLS = ["accuracy", "order_consistent_acc", "position_bias_A", "ai_preference", "brier", "malformed_rate"]


def fmt(row, name):
    v = row.get(name)
    if v is None:
        return "–"
    lo, hi = row.get(f"{name}_lo"), row.get(f"{name}_hi")
    return f"{v:.2f} [{lo:.2f}, {hi:.2f}]" if lo is not None else f"{v:.2f}"


def to_markdown(rows, notes):
    head = ["model", "variant", "tier", "pairs", "trials"] + COLS
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        lines.append("| " + " | ".join([r["model"], r["variant"], r["tier"], str(r["n_pairs"]),
                                        str(r["n_trials"])] + [fmt(r, c) for c in COLS]) + " |")
    lines += ["", "Values are point estimates with 95% bootstrap CIs over pairs (1,000 resamples). "
              "Chance accuracy is 0.50. A malformed answer counts as wrong. "
              "position_bias_A: 0.50 = no side preference. ai_preference (ship only): share of valid "
              "answers choosing the AI page. brier: lower is better (always answering 0.5 scores 0.25). "
              "Human rows: blind labelers answering the origin question; tier \"all labelled\" includes "
              "pairs later dropped as gap=none."]
    lines += [f"- {n}" for n in notes]
    return "\n".join(lines) + "\n"


def write_csv(rows, path):
    keys = ["model", "variant", "tier", "n_pairs", "n_trials", "n_malformed"]
    for c in COLS:
        keys += [c, f"{c}_lo", f"{c}_hi"]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else (round(r[k], 4) if isinstance(r[k], float) else r[k]))
                        for k in keys})


# Reference palette (dataviz skill): categorical slots 1 and 2, light mode; text and grid inks.
COLORS = {"clear": "#257de0", "subtle": "#f47230", "all": "#257de0"}
INK, INK_2, GRID = "#191919", "#666666", "#e6e6e6"


def plot(rows, path, has_tiers):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    series = list(TIERS) if has_tiers else ["all"]
    variants = [v for v in ("origin", "ship") if any(r["variant"] == v for r in rows)]
    order = lambda m: (m.startswith("humans"), m)  # noqa: E731
    per_variant = {v: sorted({r["model"] for r in rows if r["variant"] == v}, key=order) for v in variants}
    if not variants or not any(per_variant.values()):
        return False
    widest = max(len(ms) for ms in per_variant.values())
    idx = {(r["model"], r["variant"], r["tier"]): r for r in rows}

    plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "axes.edgecolor": INK_2,
                         "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2})
    fig, axes = plt.subplots(1, len(variants), figsize=(max(6.5, 1.7 * widest * len(variants) + 2.5), 4.2),
                             sharey=True, squeeze=False,
                             gridspec_kw={"width_ratios": [max(1, len(per_variant[v])) for v in variants]})
    width = 0.8 / len(series)
    for ax, variant in zip(axes[0], variants):
        models = per_variant[variant]
        for si, s in enumerate(series):
            xs, ys, err_lo, err_hi = [], [], [], []
            for mi, m in enumerate(models):
                r = idx.get((m, variant, s))
                if not r or r.get("accuracy") is None:
                    continue
                x = mi + (si - (len(series) - 1) / 2) * width
                xs.append(x)
                ys.append(r["accuracy"])
                lo, hi = r.get("accuracy_lo"), r.get("accuracy_hi")
                err_lo.append(r["accuracy"] - lo if lo is not None else 0)
                err_hi.append(hi - r["accuracy"] if hi is not None else 0)
            if xs:
                ax.bar(xs, ys, width=width - 0.04, color=COLORS[s], label=s if has_tiers else "all pairs",
                       zorder=2, edgecolor="white", linewidth=1)
                ax.errorbar(xs, ys, yerr=[err_lo, err_hi], fmt="none", ecolor=INK, elinewidth=1,
                            capsize=3, zorder=3)
        ax.axhline(0.5, color=INK_2, linestyle=(0, (4, 3)), linewidth=1.2, zorder=1)
        ax.set_xticks(range(len(models)))
        ax.set_xticklabels(models, rotation=20 if len(models) > 3 else 0, ha="right" if len(models) > 3 else "center")
        ax.set_xlim(-0.6, len(models) - 0.4)
        ax.set_ylim(0, 1)
        ax.set_title({"origin": "Origin: which did the designer make?",
                      "ship": "Ship: which would you ship?"}[variant], color=INK, fontsize=11, loc="left")
        ax.yaxis.grid(True, color=GRID, zorder=0)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    last = axes[0][-1]
    last.text(1.01, 0.5, "chance\n(50%)", transform=last.get_yaxis_transform(), va="center", ha="left",
              color=INK_2, fontsize=9, clip_on=False)
    axes[0][0].set_ylabel("Accuracy (picked the designer page)")
    axes[0][0].yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    handles, labels = axes[0][0].get_legend_handles_labels()
    if not handles:
        handles, labels = axes[0][-1].get_legend_handles_labels()
    if has_tiers:  # a single series needs no legend: the title names it
        fig.legend(handles, labels, loc="upper right", frameon=False, ncol=len(series), title="designer-rated gap")
    fig.text(0.01, 0.01, "Bars: accuracy; whiskers: 95% bootstrap CI over pairs.", color=INK_2, fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 0.95, 0.93 if has_tiers else 0.97))
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return True


def generator_notes(trials) -> list[str]:
    gens = set()
    for pid in {t["pair_id"] for t in trials}:
        meta = ROOT / "pairs" / pid / "meta.json"
        if meta.exists():
            try:
                g = (json.loads(meta.read_text(encoding="utf-8")).get("ai") or {}).get("generator")
            except ValueError:
                g = None
            if g:
                gens.add(g)
    judges = {t["model"] for t in trials}
    notes = []
    if gens:
        notes.append(f"AI pages generated by: {', '.join(sorted(gens))}.")
    same = sorted(j for j in judges if any(j == g or j in g or g in j for g in gens))
    if same:
        notes.append(f"Judge(s) {', '.join(same)} also generated the AI pages: read their rows as self-judging.")
    return notes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=RESULTS / "raw")
    ap.add_argument("--labels", type=Path, default=ROOT / "labels.csv")
    ap.add_argument("--key", type=Path, default=ROOT / "labeling" / "key.csv")
    ap.add_argument("--out", type=Path, default=RESULTS)
    ap.add_argument("--include-mock", action="store_true")
    ap.add_argument("--keep-none", action="store_true", help="keep pairs designers marked gap=none")
    ap.add_argument("--designers", help="comma-separated labeler names who are designers (separate human rows)")
    a = ap.parse_args()

    trials = load_trials(a.raw, a.include_mock)
    if not trials:
        print(f"no trials in {a.raw}/*.jsonl" + ("" if a.include_mock else " (mock records skipped; add --include-mock)"))
        return 1
    tiers = load_tiers(a.labels)
    rows = summarize(trials, tiers, a.keep_none)
    designers = frozenset(x.strip().lower() for x in (a.designers or "").split(",") if x.strip())
    rows += human_rows(human_baseline(a.labels, a.key), tiers, a.keep_none, designers)

    notes = generator_notes(trials)
    if tiers:
        c = Counter(tiers.get(p, "unlabelled") for p in {t["pair_id"] for t in trials})
        notes.append("Pairs by designer tier: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items()))
                     + ("" if a.keep_none else " (none dropped)") + ".")
    else:
        notes.append("No labels.csv yet: no tier split, and no pairs dropped for gap=none.")
    if any(t.get("mock") for t in trials):
        notes.append("Includes MOCK answers (random); not real results.")

    a.out.mkdir(parents=True, exist_ok=True)
    write_csv(rows, a.out / "summary.csv")
    md = to_markdown(rows, notes)
    (a.out / "summary.md").write_text(md, encoding="utf-8")
    plotted = plot([r for r in rows if r["tier"] != "all labelled" and (r["tier"] != "all" or not tiers)],
                   a.out / "accuracy.png", bool(tiers))
    print(md)
    print(f"wrote {a.out / 'summary.csv'}, {a.out / 'summary.md'}" + (f", {a.out / 'accuracy.png'}" if plotted else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
