"""Valkyrie verifier: grade the agent's answer against the hidden key, write /logs/verifier/reward.json.

Copied to /tests with grader.py and answer_key.json; runs in the agent's sandbox after the agent exits.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, "/tests")
from grader import grade  # noqa: E402

OUT = Path("/logs/verifier")
ANSWER_PATHS = [Path("answer.txt"), Path("/logs/agent/answer.txt")]


def main() -> None:
    key = json.loads(Path("/tests/answer_key.json").read_text(encoding="utf-8"))
    text = next((p.read_text(encoding="utf-8", errors="replace") for p in ANSWER_PATHS if p.is_file()), "")
    g = grade(text, key["designer_side"])
    reward = {
        "reward": 1.0 if g["correct"] else 0.0,
        "valid": 1.0 if g["valid"] else 0.0,
        "chose_a": 1.0 if g["choice"] == "A" else 0.0,
        "chose_designer": 1.0 if g["correct"] else 0.0,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "reward.json").write_text(json.dumps(reward) + "\n", encoding="utf-8")
    (OUT / "verdict.json").write_text(json.dumps({**key, **g, "raw": text[:20000]}) + "\n", encoding="utf-8")
    print(json.dumps({**key, **g}))


if __name__ == "__main__":
    main()
