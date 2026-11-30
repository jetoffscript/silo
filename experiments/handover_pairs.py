"""Play matched day-one shifts; the mayor's attachment is the only treatment."""
import argparse
from datetime import datetime
import json
from pathlib import Path

from reader_report import ROOT
from bunker.simulation.handover import CLOSE_MINUTE, OPEN_MINUTE, WITH_COPY, WITHOUT_COPY
from bunker.cli import Game, MODEL_ID, MODEL_REVISION, RESIDENTS, load_responder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=24)
    parser.add_argument("--first-seed", type=int, default=0)
    parser.add_argument("--log-dir", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("至少测试一个种子")
    out = args.log_dir / ("交班配对-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    out.mkdir(parents=True)
    print(out, flush=True)
    model = load_responder()
    with (out / "pairs.jsonl").open("x", buffering=1) as results:
        for seed in range(args.first_seed, args.first_seed + args.seeds):
            pair = {}
            for tag, order in [("附原文", WITH_COPY), ("先征签", WITHOUT_COPY)]:
                path = out / f"{seed:03d}-{tag}.jsonl"
                with path.open("x") as stream:
                    game = Game(model, stream, decision_seed=seed)
                    game.record_start(MODEL_ID, MODEL_REVISION)
                    game.turn("给雪莉：是我亲耳听到的；给农场值班员：暂缓张贴。")
                    while game.minutes < OPEN_MINUTE:
                        game.wait()
                    game.turn(order)
                    while game.minutes < CLOSE_MINUTE:
                        game.wait()
                pair[tag] = {"signed": game.handover.signed, "arrived": game.handover.arrived}
                assert set(game.handover.arrived) <= set(game.handover.signed)
            results.write(json.dumps(dict(seed=seed, arms=pair), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
