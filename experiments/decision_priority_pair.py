"""同一封分工信送达以后，对照居民只选行动与同时说一句自己看重什么。"""
import argparse
import json
from pathlib import Path

from desk_request_pair import (ROOT, FOLDER as SOURCE, CHECKPOINT, SENDER, RECIPIENT, POINT, TEXT,
                              Game, records, restore, reenact, outcomes, verify, wait_with_desk_request)
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder

FOLDER = ROOT / "examples/行动取舍"
BASELINE = ROOT / "examples/出发前工时/改后.jsonl"
CASES = ("改前", "改后")


def run_case(model, path, *, priorities_on_delivery, threaded_replies=False):
    with path.open("w", encoding="utf-8") as stream:
        game = Game(model, stream, decision_priorities=False, threaded_replies=threaded_replies)
        restore(game, SOURCE / CHECKPOINT)
        game.record_start(MODEL_ID, MODEL_REVISION, resumed_from=CHECKPOINT)
        wait_with_desk_request(game, SENDER, RECIPIENT, POINT, TEXT, priorities_on_delivery=priorities_on_delivery)
        while game.minutes < 1867:
            game.wait()
    print(path.stem, game.clock(), flush=True)


def run(folder):
    model = load_responder()
    folder.mkdir(parents=True, exist_ok=True)
    for label in CASES:
        run_case(model, folder / (label + ".jsonl"), priorities_on_delivery=label == "改后")

def inspect(folder):
    saved = json.loads((SOURCE / CHECKPOINT).read_text())
    paired = []
    for label in CASES:
        rows = records(folder / (label + ".jsonl"))
        assert rows[0]["decision_seed"] == 2010 and rows[0]["departure_timing"] and not rows[0]["decision_priorities"]
        assert next(e["checkpoint"] for e in rows if e["event"] == "session_restored") == saved
        letter, = [e for e in rows if e.get("source") == "对照试验来信"]
        assert (letter["sender"], letter["recipient"], letter["text"]) == (SENDER, RECIPIENT, TEXT)
        assert not any(e["event"] in ("model_error", "command") for e in rows)
        audit = verify(rows)
        assert not (audit.errors or audit.limits), (audit.errors, audit.limits)
        game, _ = reenact(rows)
        assert game.minutes == 1867
        choice = next(e for e in rows if e.get("occasion") == "泵房限时巡检" and e["resident"] == RECIPIENT)
        prompt = rows[choice["input_seq"] - 1]
        assert letter["seq"] < prompt["seq"] and choice["time"] == letter["time"] == "第 2 天 20:03"
        assert prompt.get("asks_priority", False) == (label == "改后")
        view = json.loads(prompt["messages"][-1]["content"])
        assert [SENDER, RECIPIENT, TEXT] in view["本班自主通信"] and "出发前工时" in view
        before_choice = [r for r in rows[:prompt["seq"] - 1] if r["event"] != "trial_desk_request"]
        paired.append((before_choice, view, choice["options"], choice["seed"]))
        if label == "改前":
            assert outcomes(rows) == outcomes(records(BASELINE))
        print(label, "原答", repr(choice["raw"]), "执行", choice["action"], "回退", choice["fallback"])
        for e in rows:
            if e.get("occasion") != "处理自主来信" or e["resident"] != RECIPIENT:
                continue
            incoming = json.loads(rows[e["input_seq"] - 1]["messages"][-1]["content"])
            if incoming["眼下的事"] == SENDER + "来信：" + TEXT:
                print("处理陈冬来信", e["time"], repr(e["raw"]), "选项", e["options"],
                      "执行", e["action"], "回退", e["fallback"])
        print("实际回信", [e["text"] for e in rows if e["event"] == "resident_message"
                         and e.get("reply_to") == letter["letter_id"] and e["recipient"] == SENDER])
        print("巡检", game.pump.done, "交接", game.pump.kit.signature(game) if game.pump.kit.signed else "未签")
    assert paired[0] == paired[1]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--live", action="store_true")
    cli.add_argument("--out", type=Path, default=FOLDER)
    args = cli.parse_args()
    if args.live:
        run(args.out)
    inspect(args.out)
