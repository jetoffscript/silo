"""复用种子 2010 的机械部开放局，只在一条分支增加一次明确分工请求。"""
import argparse
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bunker.tools.audit import verify
from bunker.simulation.checkpoint import restore, save, snapshot
from bunker.simulation.game import Game
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder
from bunker.tools.reenact import reenact, outcomes
from bunker.tools.replay import open_log, read_events
from bunker.simulation.trial_mail import wait_with_desk_request

SOURCE = ROOT / "examples/自主通信/2010-机械部-开.jsonl.gz"
FOLDER = ROOT / "examples/明确分工请求"
CHECKPOINT = "出发前.save.json"
SENDER, RECIPIENT, POINT = "陈冬", "季师傅", "仪表读数"
TEXT = "仪表读数这项我已经接了。你能留在交接台核对器材交接单，办完签字吗？"
CASES = ("没有额外请求", "收到明确请求")


def records(path):
    with open_log(path) as stream:
        return list(read_events(stream))


def run(folder):
    folder.mkdir(parents=True, exist_ok=True)
    base, _ = reenact(records(SOURCE), until_minute=1857)
    assert base.clock().endswith("20:02") and base.decision_seed == 2010
    save(base, folder / CHECKPOINT)
    model = load_responder()
    for label in CASES:
        with (folder / (label+".jsonl")).open("w", encoding="utf-8") as log:
            game = Game(model, log, decision_priorities=False, threaded_replies=False, work_accounts=False)
            restore(game, folder / CHECKPOINT)
            game.record_start(MODEL_ID, MODEL_REVISION, resumed_from=CHECKPOINT)
            if label == CASES[1]:
                wait_with_desk_request(game, SENDER, RECIPIENT, POINT, TEXT)
            while game.minutes < 1867:
                game.wait()
        print(label, game.clock(), flush=True)


def verify_pair(folder):
    origin = records(SOURCE)
    original, _ = reenact(origin, until_minute=1857)
    saved = json.loads((folder / CHECKPOINT).read_text())
    assert snapshot(original) == saved
    results = []
    for label in CASES:
        rows = records(folder / (label+".jsonl"))
        assert next(r["checkpoint"] for r in rows if r["event"] == "session_restored") == saved
        assert not any(r["event"] in {"command", "model_error"} for r in rows)
        audit = verify(rows)
        assert not (audit.errors or audit.limits), (audit.errors, audit.limits)
        g, _ = reenact(rows)
        assert g.clock().endswith("20:12")
        arrivals = [r for r in rows if r.get("source") == "对照试验来信"]
        assert [(r["sender"],r["recipient"],r["text"]) for r in arrivals] == (
            [(SENDER,RECIPIENT,TEXT)] if label == CASES[1] else [])
        results.append((rows,g))
    a,b = [rows for rows,_ in results]
    assert a[0] == b[0] and a[0]["decision_seed"] == 2010
    def sampled(rows):
        return {(r["time"], r["resident"], r["event"], r.get("occasion")): r["seed"]
                for r in rows if r["event"] in ("resident_decision", "social_choice") and "seed" in r}
    left, right = sampled(a), sampled(b)
    assert all(left[key] == right[key] for key in left.keys() & right.keys())
    assert outcomes(a) == outcomes([r for r in origin if r["time"] > original.clock()])
    def choice(rows):
        return next(r for r in rows if r["event"] == "resident_decision" and r["resident"] == RECIPIENT
                    and r["occasion"] == "泵房限时巡检")
    def frozen(rows):
        d = choice(rows)
        return json.loads(rows[d["input_seq"]-1]["messages"][-1]["content"])
    x,y = frozen(a),frozen(b)
    assert not any(TEXT in str(v) for v in x.values())
    assert y["本班自主通信"].pop() == [SENDER, RECIPIENT, TEXT]
    y["个人经历"].remove(f"{SENDER}给我的自主私信：{TEXT}")
    assert y == x and choice(a)["seed"] == choice(b)["seed"]
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--out", type=Path, default=FOLDER)
    args = parser.parse_args()
    if args.live:
        run(args.out)
    verify_pair(args.out)
    print("双局已核对。")
