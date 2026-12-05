import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import analyze  # noqa: E402
import run_eval  # noqa: E402
from grader import grade  # noqa: E402


def trial(pid, side, choice, model="m", variant="ship", conf=0.8, raw=None):
    raw = raw if raw is not None else json.dumps({"choice": choice, "confidence": conf})
    t = {"pair_id": pid, "model": model, "variant": variant, "designer_side": side, "raw": raw}
    t.update(grade(raw, side))
    t["chose_a"] = t["choice"] == "A" if t["valid"] else None
    t["chose_ai"] = t["choice"] != side if t["valid"] else None
    return t


# ---------------------------------------------------------------------------------------- metrics

def test_always_a_model():
    ts = [trial(p, s, "A") for p in ("p1", "p2", "p3") for s in "AB"]
    assert analyze.accuracy(ts) == 0.5
    assert analyze.order_consistent_accuracy(ts) == 0.0
    assert analyze.position_bias(ts) == 1.0
    assert analyze.ai_preference(ts) == 0.5


def test_perfect_model_and_brier():
    ts = [trial(p, s, s, conf=1.0) for p in ("p1", "p2") for s in "AB"]
    assert analyze.accuracy(ts) == 1.0 and analyze.order_consistent_accuracy(ts) == 1.0
    assert analyze.brier(ts) == 0.0 and analyze.ai_preference(ts) == 0.0


def test_malformed_is_wrong_and_excluded_from_bias():
    ts = [trial("p1", "A", None, raw="no json here"), trial("p1", "B", "A")]
    assert analyze.accuracy(ts) == 0.0
    assert analyze.malformed_rate(ts) == 0.5
    assert analyze.position_bias(ts) == 1.0  # only the valid answer counts


def test_bootstrap_ci_brackets_estimate():
    rng = random.Random(1)
    ts = [trial(f"p{i}", s, s if rng.random() < 0.7 else ("B" if s == "A" else "A"))
          for i in range(30) for s in "AB"]
    lo, hi = analyze.bootstrap_ci(ts, analyze.accuracy, random.Random(0), n_boot=300)
    assert lo <= analyze.accuracy(ts) <= hi and hi - lo < 0.4


def test_tiers_and_drop_none(tmp_path):
    labels = tmp_path / "labels.csv"
    labels.write_text("pair_id,labeler,designer_pick,gap,main_tell,notes\n"
                      "p1,x,A,clear,layout,\np1,y,A,clear,type,\n"
                      "p2,x,A,clear,layout,\np2,y,B,subtle,type,\n"
                      "p3,x,A,none,other,\np3,y,A,none,other,\n")
    tiers = analyze.load_tiers(labels)
    assert tiers == {"p1": "clear", "p2": "subtle", "p3": "none"}
    ts = [trial(p, s, s) for p in ("p1", "p2", "p3") for s in "AB"]
    rows = {(r["tier"]): r for r in analyze.summarize(ts, tiers, n_boot=50)}
    assert rows["all"]["n_pairs"] == 2 and "none" not in rows
    assert rows["clear"]["n_pairs"] == 1 and rows["subtle"]["n_pairs"] == 1
    assert rows["all"]["ai_preference"] == 0.0


def test_human_baseline(tmp_path):
    labels = tmp_path / "labels.csv"
    key = tmp_path / "key.csv"
    labels.write_text("pair_id,labeler,designer_pick,gap,main_tell,notes\np1,x,A,clear,layout,\np2,x,A,clear,layout,\n")
    key.write_text("pair_id,designer_side\np1,A\np2,B\n")
    hb = analyze.human_baseline(labels, key)
    assert [h["correct"] for h in hb] == [True, False]


def test_load_trials_skips_mock_and_dupes(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    rec = {"pair_id": "p1", "model": "m", "variant": "ship", "order": "designer_first", "designer_side": "A",
           "raw": '{"choice":"A"}', "valid": False, "correct": False, "choice": None}
    lines = [rec, rec, {**rec, "order": "ai_first", "designer_side": "B", "mock": True}]
    (raw / "m.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\nnot json\n")
    ts = analyze.load_trials(raw, include_mock=False)
    assert len(ts) == 1 and ts[0]["correct"] is True  # re-graded from raw
    assert len(analyze.load_trials(raw, include_mock=True)) == 2


# ---------------------------------------------------------------------------------------- runner

def make_pairs(root: Path):
    from PIL import Image
    for pid, kept, has_ai in [("a", True, True), ("b", True, True), ("c", False, True), ("d", True, False)]:
        d = root / pid
        d.mkdir(parents=True)
        Image.new("RGB", (1440, 2000), "white").save(d / "original.png")
        if has_ai:
            Image.new("RGB", (1440, 1800), "gray").save(d / "ai.png")
        (d / "meta.json").write_text(json.dumps({"pair_id": pid, "kept": kept}))


def test_runner_mock_resume_and_orders(tmp_path, monkeypatch):
    make_pairs(tmp_path / "pairs")
    monkeypatch.setattr(run_eval, "PAIRS", tmp_path / "pairs")
    monkeypatch.setattr(run_eval, "RAW", tmp_path / "raw")
    monkeypatch.setattr(run_eval, "ERRORS", tmp_path / "errors")
    assert run_eval.ready_pairs() == ["a", "b"]
    assert run_eval.select_pairs("b,c") == ["b"]

    todo = run_eval.plan_trials(["mock-a"], ["origin", "ship"], ["a", "b"])
    assert len(todo) == 8
    for t in todo:
        run_eval.run_trial(t, mock=True, max_tokens=100)
    recs = [json.loads(x) for x in (tmp_path / "raw" / "mock-a.jsonl").read_text().splitlines()]
    assert len(recs) == 8
    assert {(r["order"], r["designer_side"]) for r in recs} == {("designer_first", "A"), ("ai_first", "B")}
    assert all({"pair_id", "model", "variant", "order", "designer_side", "raw", "valid", "correct",
                "choice", "confidence", "reasons", "usage", "ts"} <= set(r) for r in recs)
    assert run_eval.plan_trials(["mock-a"], ["origin", "ship"], ["a", "b"]) == []  # resume


def test_runner_image_order(tmp_path, monkeypatch):
    make_pairs(tmp_path / "pairs")
    monkeypatch.setattr(run_eval, "PAIRS", tmp_path / "pairs")
    a, b = run_eval.images_for({"pair_id": "a", "designer_side": "B"})
    assert a.name == "ai.png" and b.name == "original.png"


def test_api_error_is_logged_not_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr(run_eval, "RAW", tmp_path / "raw")
    monkeypatch.setattr(run_eval, "ERRORS", tmp_path / "errors")

    def boom(*a, **k):
        raise RuntimeError("503 upstream")

    monkeypatch.setattr(run_eval, "mock_chat", boom)
    ok, status = run_eval.run_trial({"pair_id": "a", "model": "m", "variant": "ship", "order": "designer_first",
                                     "designer_side": "A"}, mock=True, max_tokens=10)
    assert not ok and not (tmp_path / "raw").exists()
    assert "503" in (tmp_path / "errors" / "m.jsonl").read_text()


def test_human_rows_all_labelled_and_designer_split(tmp_path):
    labels = tmp_path / "labels.csv"
    key = tmp_path / "key.csv"
    # p3 is gap=none and both got it wrong: it must count in "all labelled" but not in "all"
    labels.write_text("pair_id,labeler,designer_pick,gap,main_tell,notes\n"
                      "p1,dana,A,clear,layout,\np1,chelsea,A,clear,layout,\n"
                      "p2,dana,B,subtle,type,\np2,chelsea,A,subtle,type,\n"
                      "p3,dana,A,none,other,\np3,chelsea,A,none,other,\n")
    key.write_text("pair_id,designer_side\np1,A\np2,B\np3,B\n")
    tiers = analyze.load_tiers(labels)
    hb = analyze.human_baseline(labels, key)

    rows = {r["tier"]: r for r in analyze.human_rows(hb, tiers)}
    assert rows["all labelled"]["n_pairs"] == 3 and rows["all labelled"]["accuracy"] == 3 / 6
    assert rows["all"]["n_pairs"] == 2 and rows["all"]["accuracy"] == 3 / 4

    split = {(r["model"], r["tier"]): r for r in analyze.human_rows(hb, tiers, designers=frozenset({"dana"}))}
    assert split[("humans (designers)", "all")]["accuracy"] == 1.0
    assert split[("humans (non-designers)", "all")]["accuracy"] == 0.5
