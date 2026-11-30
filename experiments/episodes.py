"""Run matched two-day games and check world invariants against actual event logs."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import time

from reader_report import ROOT
from bunker.simulation.checkpoint import save
from bunker.simulation.dispatch import END
from bunker.simulation.handover import CLOSE_MINUTE, OPEN_MINUTE, WITH_COPY, WITHOUT_COPY
from bunker.cli import Game, MODEL_ID, MODEL_REVISION, RESIDENTS, load_responder
from bunker.simulation.world import ARCHIVIST, SHIRLEY, WORKER

POLICIES = {
    "附原文-两处": (WITH_COPY, "派工：机械部、IT部"),
    "先征签-两处": (WITHOUT_COPY, "派工：机械部、IT部"),
    "附原文-同表": (WITH_COPY, "派工：机械部、农场"),
}


def advance(game, target):
    while game.minutes < target:
        game.wait()


def episode(model, seed, policy, path, keep_save=False):
    form, assignments = POLICIES[policy]
    beginning = time.monotonic()
    with path.open("x", encoding="utf-8") as stream:
        game = Game(model, stream, decision_seed=seed)
        game.record_start(MODEL_ID, MODEL_REVISION)
        game.turn("给雪莉：是我亲耳听到的；给农场值班员：暂缓张贴。")
        advance(game, 7)
        if game.world.question_pending:
            game.turn("给雪莉：我记不清逐字原话。")
        advance(game, OPEN_MINUTE)
        game.turn(form)
        advance(game, CLOSE_MINUTE)
        game.turn("下一天")
        game.turn(assignments)
        advance(game, END)
        if keep_save:
            save(game, path.with_suffix(".save.json"))
    events = [json.loads(line) for line in path.read_text().splitlines()]
    (closed,) = [e for e in events if e["event"] == "dispatch_closed"]
    assert len(closed["assigned"]) == 2 and len(set(closed["assigned"])) == 2
    assert set(closed["attended"]) <= set(closed["assigned"])
    assert len(closed["completed"]) == len(set(closed["completed"]))
    assert ARCHIVIST in closed["completed"] or ARCHIVIST not in closed["attended"]
    receipts = [e for e in events if e["event"] == "inspection"]
    assert [e["resident"] for e in receipts] == closed["attended"]
    assert set(game.handover.arrived) <= set(game.handover.signed)
    if form == WITHOUT_COPY:
        assert not game.handover.signed  # First command deferred posting in all arms.
    if closed["shared_to"] is not None:
        holder = game.dispatch.requested_from
        assert holder in (SHIRLEY, WORKER) and holder in closed["attended"]
        assert any(
            e["event"] == "resident_message"
            and e["sender"] == holder
            and e["recipient"] == closed["shared_to"]
            and "W-07" in e["text"]
            for e in events
        )
    assert not any(e["event"] == "model_error" for e in events)
    choices = [e for e in events if e["event"] == "resident_decision" and "fallback" in e]
    return dict(
        seed=seed,
        policy=policy,
        signed=game.handover.signed,
        arrived=game.handover.arrived,
        assigned=closed["assigned"],
        attended=closed["attended"],
        completed=closed["completed"],
        shared_to=closed["shared_to"],
        choices=len(choices),
        fallbacks=sum(e["fallback"] for e in choices),
        elapsed=round(time.monotonic() - beginning, 3),
        file=path.name,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=16)
    parser.add_argument("--first-seed", type=int, default=0)
    parser.add_argument("--log-dir", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("至少测试一个种子")
    out = args.log_dir / ("两日验收-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    out.mkdir(parents=True)
    print(out, flush=True)
    model = load_responder()
    with (out / "results.jsonl").open("x", buffering=1) as results:
        for seed in range(args.first_seed, args.first_seed + args.seeds):
            for tag in POLICIES:
                row = episode(model, seed, tag, out / f"{seed:04d}-{tag}.jsonl")
                results.write(json.dumps(row, ensure_ascii=False) + "\n")
            if (seed - args.first_seed + 1) % 8 == 0:
                print(f"已完成 {seed-args.first_seed+1} 组，每组三局", flush=True)


if __name__ == "__main__":
    main()
