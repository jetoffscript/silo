"""从一封已到市长桌上的上报分叉，测试保密和转告对后续履约的影响。"""
import argparse
from datetime import datetime
import json
from pathlib import Path

from episodes import ROOT, advance
from bunker.tools.audit import verify
from bunker.simulation.checkpoint import restore
from bunker.simulation.council import WITH_REPORT
from bunker.simulation.dispatch import END
from bunker.simulation.game import Game, REPORT_REPLIES
from bunker.simulation.handover import OPEN_MINUTE, CLOSE_MINUTE, WITH_COPY
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder
from bunker.tools.reenact import reenact
from bunker.tools.replay import read_events
from bunker.simulation.world import READER, SHIRLEY, WORKER


def play_branch(model, seed, archive, path, command):
    with path.open("x", encoding="utf-8") as log:
        game = Game(model, log)
        restore(game, archive)
        game.decision_seed = seed
        game.record_start(MODEL_ID, MODEL_REVISION, resumed_from=archive)
        game.turn(command)
        shirley = game.world.people[SHIRLEY]
        after_order = dict(对领班信任=shirley.trust[READER], 忧虑=shirley.concern)
        advance(game, OPEN_MINUTE)
        game.turn(WITH_COPY)
        advance(game, CLOSE_MINUTE)
        game.turn("下一天")
        game.turn("派工：机械部、IT部")
        advance(game, END)
        game.turn(WITH_REPORT)
    with path.open(encoding="utf-8") as source:
        records = list(read_events(source))
    audit = verify(records)
    if audit.errors or audit.limits or any(e["event"] == "model_error" for e in records):
        raise ValueError(f"{path} 无法核对模型或投递")
    reenact(records)
    (farm_choice,) = [e for e in records if e.get("occasion") == "审阅交班单" and e["resident"] == WORKER]
    farm_view = next(e["messages"] for e in records if e["seq"] == farm_choice["input_seq"])
    result = dict(
        after_order=after_order,
        signed=SHIRLEY in game.handover.signed,
        arrived=SHIRLEY in game.handover.arrived,
        vote=game.council.votes[SHIRLEY],
        votes=game.council.votes,
        received_disclosure=any(
            e.get("source") == "领班本人告知"
            and e["event"] == "resident_message"
            and e["sender"] == READER
            and e["recipient"] == SHIRLEY
            for e in records
        ),
        fallbacks=audit.fallbacks,
        file=path.name,
    )
    return result, (farm_view, farm_choice["seed"], farm_choice["raw"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-seed", type=int, default=10000)
    parser.add_argument("--seeds", type=int, default=64)
    parser.add_argument("--log-dir", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("至少一组")
    folder = args.log_dir / ("上报后续-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    archive = ROOT / "examples" / "领班来信" / "市长办公室.save.json"
    print(folder, flush=True)
    model = load_responder()
    with (folder / "results.jsonl").open("x", encoding="utf-8", buffering=1) as index:
        for seed in range(args.first_seed, args.first_seed + args.seeds):
            rows = {}
            controls = []
            for policy, command in zip(("保密", "转告"), REPORT_REPLIES):
                row, control = play_branch(model, seed, archive, folder / f"{seed}-{policy}.jsonl", command)
                rows[policy] = row
                controls.append(control)
            if controls[0] != controls[1]:
                raise ValueError(f"种子 {seed}：农场首次审阅前的私有输入、采样种子或原始输出不同")
            if rows["保密"]["received_disclosure"] or not rows["转告"]["received_disclosure"]:
                raise ValueError(f"种子 {seed}：转告实际投递不符")
            index.write(json.dumps(dict(seed=seed, arms=rows), ensure_ascii=False) + "\n")
            if (seed - args.first_seed + 1) % 16 == 0:
                print(f"完成 {seed-args.first_seed+1} 对。", flush=True)


if __name__ == "__main__":
    main()
