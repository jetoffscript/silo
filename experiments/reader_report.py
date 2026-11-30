"""Run full day-one games with fixed commands and vary only the foreman's profile."""
import argparse
import json
from copy import deepcopy
from datetime import datetime
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bunker.cli import Game, MODEL_ID, MODEL_REVISION, RESIDENTS, load_responder
from bunker.simulation.checkpoint import save
from bunker.simulation.world import DEFAULT_PROFILES, READER, SHIRLEY

# (trust in Shirley, initial concern, initial energy, optional trust in mayor)
CASES = [
    (85, 59, 62, None),
    (15, 59, 62, None),
    (15, 95, 62, None),
    (15, 95, 95, None),
    (0, 100, 100, None),
    (15, 95, 95, 85),
    (0, 100, 100, 100),
    (25, 80, 70, 90),
    (5, 85, 62, 85),
    (15, 59, 62, 95),
    (15, 95, 62, 95),
]
FIRST = "给雪莉：是我亲耳听到的；给农场值班员：同意张贴。"
SECOND = "给雪莉：你先回去值班。"


def run_case(respond, folder, profile, decision_seed=None):
    folder.mkdir()
    path = folder / "residents.json"
    path.write_text(json.dumps(profile, ensure_ascii=False, indent=2))
    with (folder / "events.jsonl").open("x") as stream:
        game = Game(respond, stream, path, decision_seed=decision_seed)
        game.record_start(MODEL_ID, MODEL_REVISION)
        game.turn(FIRST)
        while game.minutes < 7:
            game.wait()
        game.turn(SECOND)
        before = len(game.mayor_mail)

        def shirley_view():
            return {
                "市长通信": deepcopy(game.history[SHIRLEY][1:]),
                "个人经历": list(game.world.people[SHIRLEY].observations),
            }

        previous_view = shirley_view()
        while game.minutes < 12:
            game.wait()
        game.emit(
            "experiment_audit",
            mayor_new_mail=game.mayor_mail[before:],
            shirley_before=previous_view,
            shirley_after=shirley_view(),
            baseline_minute="13:13",
        )
        if game.world.report_status == "待批复":
            save(game, folder / "市长待批复.save.json")
    events = [json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines()]
    decisions = [e for e in events if e.get("occasion") == "处理雪莉的核实来信"]
    inputs = [e for e in events if e["event"] == "action_input" and e["resident"] == READER]
    if not inputs:
        assert not decisions
        return []
    mail = json.loads(inputs[0]["messages"][1]["content"])["私信"]
    assert mail == "你手头还有朱丽叶当时说话的逐字记录吗？"
    assert all("回去值班" not in str(e["messages"]) for e in inputs)
    if any(e["action"] == "告诉市长" for e in decisions):
        assert any(e["from"] == READER and mail in e["text"] for e in game.mayor_mail[before:])
        assert previous_view == shirley_view()
    return [(e["time"], e["raw"], e["action"], e["fallback"]) for e in decisions]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    folder = args.log_dir / ("领班上报-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    print(folder, flush=True)
    respond = load_responder()
    initial = json.loads(DEFAULT_PROFILES.read_text())
    results = []
    for i, (trust, concern, energy, mayor) in enumerate(CASES, 1):
        profile = deepcopy(initial)
        reader = profile[READER]
        reader.update(忧虑=concern, 精力=energy)
        reader["信任"][SHIRLEY] = trust
        if mayor is not None:
            reader["信任"]["市长"] = mayor
        actions = run_case(respond, folder / f"{i:02d}", profile)
        result = {"case": i, "profile": reader, "actions": actions}
        results.append(result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
    (folder / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
