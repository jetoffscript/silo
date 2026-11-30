"""在陈冬的同一封分工信上，对照有无回信前工时测算。"""
import argparse
import json
from pathlib import Path

from desk_request_pair import (ROOT, FOLDER as SOURCE, CHECKPOINT, SENDER, RECIPIENT, POINT, TEXT,
                              Game, records, restore, reenact, outcomes, verify, wait_with_desk_request)
from work_account_pair import FOLDER as BASELINE, isolated_draft, draft_data
from bunker.simulation.checkpoint import restore_data, snapshot
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder

FOLDER = ROOT / "examples/回信工时"
CASES = ("改前", "改后")


def run(folder):
    model = load_responder()
    folder.mkdir(parents=True, exist_ok=True)
    for label in CASES:
        path = folder / (label + ".jsonl")
        with path.open("w", encoding="utf-8") as stream:
            game = Game(model, stream, decision_priorities=False, threaded_replies=False, work_accounts=True, reply_timing=label == "改后", departure_timing=False)
            restore(game, SOURCE / CHECKPOINT)
            game.record_start(MODEL_ID, MODEL_REVISION, resumed_from=CHECKPOINT)
            wait_with_desk_request(game, SENDER, RECIPIENT, POINT, TEXT)
            while game.minutes < 1867:
                game.wait()
        isolated_draft(records(path), model, folder, label + "未投递草稿.json")
        print(label, game.clock(), flush=True)


def inspect(folder):
    saved = json.loads((SOURCE / CHECKPOINT).read_text())
    baseline = records(BASELINE / "改后.jsonl")
    decisions = []
    configurations = []
    for label in CASES:
        rows = records(folder / (label + ".jsonl"))
        start = rows[0]
        configurations.append({k: v for k, v in start.items() if k != "reply_timing"})
        assert next(e["checkpoint"] for e in rows if e["event"] == "session_restored") == saved
        assert start["decision_seed"] == 2010 and start["work_accounts"] and start["reply_timing"] == (label == "改后")
        assert not any(e["event"] in ("model_error", "command") for e in rows)
        letter, = [e for e in rows if e.get("source") == "对照试验来信"]
        assert (letter["sender"], letter["recipient"], letter["text"]) == (SENDER, RECIPIENT, TEXT)
        audit = verify(rows)
        assert not (audit.errors or audit.limits), (audit.errors, audit.limits)
        game, _ = reenact(rows)
        assert game.minutes == 1867
        saved_end = snapshot(game)
        restore_data(game, saved_end)
        assert snapshot(game) == saved_end
        choice, = [e for e in rows if e.get("occasion") == "处理自主来信" and e["resident"] == RECIPIENT
                   and json.loads(rows[e["input_seq"]-1]["messages"][-1]["content"])["眼下的事"].endswith(TEXT)]
        view = json.loads(rows[choice["input_seq"]-1]["messages"][-1]["content"])
        request, = [q for q in view["我的分工记录"]["收到的分工请求"] if q["信号"] == letter["letter_id"]]
        timing = request.pop("履约测算", None)
        assert bool(timing) == (label == "改后")
        decisions.append((view, choice["seed"], choice["time"], letter["letter_id"]))
        replies = [e for e in rows if e["event"] == "resident_message" and e.get("reply_to") == letter["letter_id"]]
        draft_path = folder / (label + "未投递草稿.json")
        if replies:
            assert not draft_path.exists()
        else:
            draft = json.loads(draft_path.read_text())
            assert draft["已投递"] is False and draft["实际决定序号"] == choice["seq"]
            assert draft["模型种子"] == 3639576992
            class RecordedDraft:
                def sample_action(self, messages, seed):
                    assert messages == draft["输入"] and seed == draft["模型种子"]
                    return draft["模型原答"]
            assert draft_data(rows, RecordedDraft()) == draft
            assert json.loads(draft["输入"][-1]["content"])["本信请求"].get("履约测算") == timing
        if label == "改前":
            assert outcomes(rows) == outcomes(baseline)
            if not replies:
                assert draft["草稿"] == json.loads((BASELINE / "未投递草稿.json").read_text())["草稿"]
    assert decisions[0] == decisions[1] and configurations[0] == configurations[1]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--live", action="store_true")
    cli.add_argument("--out", type=Path, default=FOLDER)
    args = cli.parse_args()
    if args.live:
        run(args.out)
    inspect(args.out)
    print("两局已核验同档、同信、同种子，并重演至 20:12。")
