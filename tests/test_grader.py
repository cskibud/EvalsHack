import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from grader import build_prompt, grade, parse_answer  # noqa: E402


# --- cases required by HANDOFF.md --------------------------------------------------------------

def test_clean_json():
    g = grade('{"choice": "A", "confidence": 0.7, "reasons": ["three-card row", "default fonts"]}', "A")
    assert g == {"valid": True, "correct": True, "choice": "A", "confidence": 0.7,
                 "reasons": ["three-card row", "default fonts"]}


def test_json_in_code_fence():
    text = 'Here is my answer:\n```json\n{"choice": "B", "confidence": 0.6, "reasons": []}\n```'
    g = grade(text, "B")
    assert g["valid"] and g["correct"] and g["choice"] == "B"


def test_think_block_before_json():
    text = ('<think>Page A has {"choice": "A"} style generic cards... actually B is more deliberate.</think>\n'
            '{"choice": "B", "confidence": 0.8, "reasons": ["type scale"]}')
    g = grade(text, "B")
    assert g["valid"] and g["correct"] and g["confidence"] == 0.8


def test_lowercase_choice():
    g = grade('{"choice": "a", "confidence": 0.9}', "A")
    assert g["valid"] and g["choice"] == "A" and g["correct"]


def test_missing_confidence():
    g = grade('{"choice": "B", "reasons": ["x"]}', "A")
    assert g["valid"] and not g["correct"] and g["confidence"] is None


def test_prose_without_json_is_invalid():
    g = grade("I think page A was made by the designer because of its typography.", "A")
    assert g == {"valid": False, "correct": False, "choice": None, "confidence": None, "reasons": []}


def test_two_json_objects_last_wins():
    text = ('Format: {"choice": "A", "confidence": 0.5, "reasons": []}\n'
            'Final answer: {"choice": "B", "confidence": 0.75, "reasons": ["spacing"]}')
    p = parse_answer(text)
    assert p["choice"] == "B" and p["confidence"] == 0.75


# --- extra edge cases --------------------------------------------------------------------------

@pytest.mark.parametrize("text", [None, "", "   ", "{", '{"choice": "C"}', '{"answer": "A"}',
                                  '{"choice": null}', '{"choice": ["A"]}', "<think>A is better",
                                  "[1, 2]"])
def test_malformed(text):
    assert parse_answer(text) is None
    assert grade(text, "A")["valid"] is False


def test_unclosed_think_with_no_answer_is_invalid():
    assert parse_answer('<think>{"choice": "A"} hmm, still deciding') is None


def test_orphan_close_think():
    assert parse_answer('reasoning {"choice":"A"} </think>{"choice":"B"}')["choice"] == "B"


def test_braces_inside_strings():
    p = parse_answer('{"choice": "A", "confidence": 0.6, "reasons": ["uses {curly} quotes }"]}')
    assert p["choice"] == "A" and p["reasons"] == ["uses {curly} quotes }"]


def test_page_prefix_and_percent_confidence():
    p = parse_answer('{"choice": "Page B", "confidence": "80%"}')
    assert p["choice"] == "B" and p["confidence"] == 0.8


def test_confidence_clipped_and_bad_values():
    assert parse_answer('{"choice": "A", "confidence": 1.7}')["confidence"] == 1.0
    assert parse_answer('{"choice": "A", "confidence": 250}')["confidence"] == 1.0
    assert parse_answer('{"choice": "A", "confidence": -0.2}')["confidence"] == 0.0
    assert parse_answer('{"choice": "A", "confidence": "high"}')["confidence"] is None
    assert parse_answer('{"choice": "A", "confidence": true}')["confidence"] is None


def test_reasons_not_a_list():
    assert parse_answer('{"choice": "A", "reasons": "generic hero"}')["reasons"] == ["generic hero"]


def test_designer_side_validation():
    assert grade('{"choice":"b"}', "b")["correct"]
    with pytest.raises(ValueError):
        grade('{"choice":"A"}', "C")


def test_build_prompt_variants():
    for v in ("origin", "ship"):
        p = build_prompt(v)
        assert '"choice"' in p and "A" in p and "B" in p
    assert "designer" in build_prompt("origin") and "ship" in build_prompt("ship")
    with pytest.raises(ValueError):
        build_prompt("other")


def test_cli(tmp_path):
    f = tmp_path / "answer.txt"
    f.write_text('```json\n{"choice": "B", "confidence": 0.65}\n```')
    out = subprocess.run([sys.executable, str(ROOT / "grader.py"), str(f), "B"],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out)["correct"] is True
