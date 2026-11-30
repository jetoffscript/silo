"""比较同一班次在出发前是否能看到两处工作的工时测算。"""
import argparse
import json
from pathlib import Path

from desk_request_pair import (ROOT, FOLDER as SOURCE, CHECKPOINT, SENDER, RECIPIENT, POINT, TEXT,
                              Game, records, restore, reenact, outcomes, verify, wait_with_desk_request)
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder

FOLDER = ROOT / "examples/出发前工时"
BASELINE = ROOT / "examples/回信工时/改后.jsonl"
CASES = ("改前", "改后")


def run(folder):
    model = load_responder()
    folder.mkdir(parents=True, exist_ok=True)
    for label in CASES:
        with (folder / (label + ".jsonl")).open("w", encoding="utf-8") as stream:
            game = Game(model, stream, decision_priorities=False, threaded_replies=False, departure_timing=label == "改后")
            restore(game, SOURCE / CHECKPOINT)
            game.record_start(MODEL_ID, MODEL_REVISION, resumed_from=CHECKPOINT)
            wait_with_desk_request(game, SENDER, RECIPIENT, POINT, TEXT)
            while game.minutes < 1867:
                game.wait()
        print(label, game.clock(), flush=True)


def inspect(folder):
    saved = json.loads((SOURCE / CHECKPOINT).read_text())
    paired = []
    for label in CASES:
        rows = records(folder / (label + ".jsonl"))
        start = rows[0].copy()
        assert start.pop("departure_timing") == (label == "改后")
        assert start["decision_seed"] == 2010 and start["reply_timing"]
        assert next(e["checkpoint"] for e in rows if e["event"] == "session_restored") == saved
        letter, = [e for e in rows if e.get("source") == "对照试验来信"]
        assert (letter["sender"], letter["recipient"], letter["text"]) == (SENDER, RECIPIENT, TEXT)
        assert not any(e["event"] in ("model_error", "command") for e in rows)
        audit = verify(rows)
        assert not (audit.errors or audit.limits), (audit.errors, audit.limits)
        game, _ = reenact(rows)
        assert game.minutes == 1867
        choice = next(e for e in rows if e.get("occasion") == "泵房限时巡检" and e["resident"] == RECIPIENT)
        assert letter["seq"] < choice["input_seq"] and letter["time"] == choice["time"] == "第 2 天 20:03"
        prompt = rows[choice["input_seq"] - 1]["messages"]
        view = json.loads(prompt[-1]["content"])
        budget = view.pop("出发前工时", None)
        assert bool(budget) == (label == "改后")
        assert [SENDER, RECIPIENT, TEXT] in view["本班自主通信"]
        paired.append((start, letter, prompt[:-1], view, choice["options"], choice["seed"]))
        if label == "改前":
            assert outcomes(rows) == outcomes(records(BASELINE))
        else:
            print("季师傅选前看到", json.dumps(budget, ensure_ascii=False))
        print(label, choice["raw"], "实际选择", choice["action"], "回退", choice["fallback"])
        print("回给陈冬", [e["text"] for e in rows if e["event"] == "resident_message"
                         and e.get("reply_to") == letter["letter_id"] and e["recipient"] == SENDER])
        print("巡检签字", game.pump.done, "交接签字", game.pump.kit.worker if game.pump.kit.signed else "无人")
    assert paired[0] == paired[1]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--live", action="store_true")
    cli.add_argument("--out", type=Path, default=FOLDER)
    args = cli.parse_args()
    if args.live:
        run(args.out)
    inspect(args.out)
