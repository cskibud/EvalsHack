# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Dataset score for Valkyrie/Harbor: `uv run metric.py -i rewards.jsonl -o metric.json`.

Each input line is one task's reward.json ({"reward", "valid", "chose_a", "chose_designer"}) or null
(no reward: counted as wrong and malformed).
"""

import argparse
import json


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("-i", "--input", required=True)
    ap.add_argument("-o", "--output", required=True)
    a = ap.parse_args()
    rows = [json.loads(line) for line in open(a.input, encoding="utf-8") if line.strip()]
    n = len(rows)
    rewards = [float((r or {}).get("reward", 0.0)) for r in rows]
    valid = [r for r in rows if r and r.get("valid", 0) >= 1]
    out = {
        "accuracy": sum(rewards) / n if n else 0.0,
        "malformed_rate": 1 - len(valid) / n if n else 0.0,
        "position_bias_a": sum(r.get("chose_a", 0) for r in valid) / len(valid) if valid else 0.0,
        "designer_pick_rate": sum(r.get("chose_designer", 0) for r in valid) / len(valid) if valid else 0.0,
        "n_tasks": float(n),
    }
    with open(a.output, "w", encoding="utf-8") as f:
        json.dump(out, f)


if __name__ == "__main__":
    main()
