"""同一存档、模型和分工请求，对照居民是否有个人分工记录。"""
import argparse
import io
import json
from pathlib import Path

from desk_request_pair import (ROOT, FOLDER as PREVIOUS, CHECKPOINT, SENDER, RECIPIENT, POINT, TEXT,
                              Game, records, restore, reenact, outcomes, verify, wait_with_desk_request)
from bunker.simulation.checkpoint import snapshot
from bunker.simulation.work_account import work_account
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder

FOLDER = ROOT / "examples/个人分工记录"
LABELS = ("改前", "改后")


def run(folder):
    model = load_responder()
    folder.mkdir(parents=True, exist_ok=True)
    for label in LABELS:
        with (folder / (label+".jsonl")).open("w", encoding="utf-8") as stream:
            game = Game(model, stream, decision_priorities=False, threaded_replies=False, work_accounts=label == "改后", reply_timing=False)
            restore(game, PREVIOUS/CHECKPOINT)
            game.record_start(MODEL_ID, MODEL_REVISION, resumed_from=CHECKPOINT)
            wait_with_desk_request(game, SENDER, RECIPIENT, POINT, TEXT)
            while game.minutes < 1867:
                game.wait()
        print(label, game.clock(), flush=True)
    isolated_draft(records(folder/"改后.jsonl"), model, folder)


def inspect(folder):
    saved = json.loads((PREVIOUS/CHECKPOINT).read_text())
    baseline = records(PREVIOUS/"收到明确请求.jsonl")
    cases = []
    for label in LABELS:
        rows = records(folder / (label+".jsonl"))
        assert next(r["checkpoint"] for r in rows if r["event"] == "session_restored") == saved
        assert rows[0]["decision_seed"] == 2010 and rows[0]["work_accounts"] == (label == "改后")
        assert not any(r["event"] in {"command", "model_error"} for r in rows)
        letter, = [r for r in rows if r.get("source") == "对照试验来信"]
        assert (letter["sender"], letter["recipient"], letter["text"]) == (SENDER, RECIPIENT, TEXT)
        audit = verify(rows)
        assert not (audit.errors or audit.limits), (audit.errors,audit.limits)
        game, _ = reenact(rows)
        assert game.clock().endswith("20:12")
        cases.append((rows, game))
    assert outcomes(cases[0][0]) == outcomes(baseline)
    def work_choice(rows):
        return next(r for r in rows if r.get("occasion") == "泵房限时巡检" and r["resident"] == RECIPIENT)
    old, new = [work_choice(rows) for rows, _ in cases]
    assert (old["seed"], old["options"]) == (new["seed"], new["options"])
    views = []
    for (rows, _), choice in zip(cases, (old, new)):
        view = json.loads(rows[choice["input_seq"]-1]["messages"][-1]["content"])
        assert [SENDER, RECIPIENT, TEXT] in view["本班自主通信"]
        views.append(view)
    account = views[1].pop("我的分工记录")
    assert views[0] == views[1]
    assert any(q["发件人"] == SENDER and q["被请求人"] == RECIPIENT and q["发件人原文"] == TEXT
               for q in account["收到的分工请求"])
    return cases


def draft_data(rows, model):
    """若本人没有寄回信，单独复测措辞。复用正式写信入口，不调用投递或工作结算。"""
    letter, = [r for r in rows if r.get("source") == "对照试验来信"]
    if any(r["event"] == "resident_message" and r.get("reply_to") == letter["letter_id"] for r in rows):
        return None
    choice = next(r for r in rows if r.get("occasion") == "处理自主来信" and r["resident"] == RECIPIENT
                  and TEXT in rows[r["input_seq"]-1]["messages"][-1]["content"]
                  and json.loads(rows[r["input_seq"]-1]["messages"][-1]["content"])["眼下的事"].endswith(TEXT))
    elapsed = sum(r["event"] == "tick" and r["time"] <= choice["time"] for r in rows)
    initial = next(r["checkpoint"]["minutes"] for r in rows if r["event"] == "session_restored")
    game, _ = reenact(rows, until_minute=initial+elapsed)
    msg = game.contact.letters[letter["letter_id"]-1]
    view = json.loads(rows[choice["input_seq"]-1]["messages"][-1]["content"])
    del view["可选行动"]
    assert view.pop("我的分工记录") == work_account(game, RECIPIENT, msg["id"])
    before = snapshot(game)
    game.log, game.respond = io.StringIO(), model
    body = game.contact.compose(game, RECIPIENT, SENDER, view, msg)
    assert before == snapshot(game)
    prompt, result = [json.loads(line) for line in game.log.getvalue().splitlines()]
    return {"说明": "仅假设本人选择写信；独立措辞复测，未投递。", "实际决定序号": choice["seq"],
            "已投递": False, "时刻": game.clock(), "输入": prompt["messages"], "模型种子": result["seed"],
            "模型原答": result["raw"], "草稿": body}


def isolated_draft(rows, model, folder, filename="未投递草稿.json"):
    data = draft_data(rows, model)
    path = folder / filename
    if data is None:
        path.unlink(missing_ok=True)
    else:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--live", action="store_true")
    cli.add_argument("--out", type=Path, default=FOLDER)
    args = cli.parse_args()
    if args.live:
        run(args.out)
    inspect(args.out)
    print("两局通过离线重演。")
