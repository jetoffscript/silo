"""从同一存档验证“回信”能否沿当前原信往返。"""
import argparse
import json
from pathlib import Path

from decision_priority_pair import CASES, FOLDER as PREVIOUS, run_case
from desk_request_pair import ROOT, FOLDER as SOURCE, CHECKPOINT, SENDER, RECIPIENT, TEXT, records, reenact, verify, outcomes
from bunker.agents.inference import load_responder

FOLDER = ROOT / "examples/回给发件人"


def run(folder):
    folder.mkdir(parents=True, exist_ok=True)
    model = load_responder()
    for label in CASES:
        run_case(model, folder / (label + ".jsonl"), priorities_on_delivery=True, threaded_replies=label == "改后")


def inspect(folder):
    saved = json.loads((SOURCE / CHECKPOINT).read_text())
    paired = []
    for label in CASES:
        rows = records(folder / (label + ".jsonl"))
        start = rows[0].copy()
        assert start.pop("threaded_replies") == (label == "改后") and start["decision_seed"] == 2010
        assert next(e["checkpoint"] for e in rows if e["event"] == "session_restored") == saved
        root, = [e for e in rows if e.get("source") == "对照试验来信"]
        assert (root["sender"], root["recipient"], root["text"]) == (SENDER, RECIPIENT, TEXT)
        assert not any(e["event"] in ("model_error", "command") for e in rows)
        audit = verify(rows)
        assert not (audit.errors or audit.limits), (audit.errors, audit.limits)
        game, _ = reenact(rows)
        assert game.minutes == 1867
        choice, = [e for e in rows if e.get("occasion") == "处理自主来信" and e["resident"] == RECIPIENT and
                   json.loads(rows[e["input_seq"] - 1]["messages"][-1]["content"])["眼下的事"] == SENDER + "来信：" + TEXT]
        prompt = rows[choice["input_seq"] - 1]
        paired.append((start, root, prompt, choice["raw"], choice["options"], choice["seed"]))
        if label == "改前":
            assert outcomes(rows) == outcomes(records(PREVIOUS / "改后.jsonl"))
        print(label, choice["time"], repr(choice["raw"]), "执行", choice["action"], "回退", choice["fallback"])
        thread = {root["letter_id"]}
        for e in rows:
            if e.get("reply_to") not in thread:
                continue
            if e["event"] == "resident_message":
                thread.add(e["letter_id"])
                print(e["time"], e["sender"], "→", e["recipient"], repr(e["text"]))
            elif e["event"] == "resident_decision":
                print(e["time"], e["resident"], repr(e["raw"]), "执行", e["action"], "回退", e["fallback"])
            elif e["event"] == "social_choice":
                print(e["time"], "起草", e["resident"], repr(e["raw"]), e["status"])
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
