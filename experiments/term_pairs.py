"""从同一份试行班存档复测排班期限，保存每一对本机推理日志。"""
import argparse
import json
from datetime import datetime
from pathlib import Path

from reader_report import ROOT
from bunker.tools.audit import verify
from bunker.simulation.checkpoint import restore
from bunker.simulation.game import Game
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder
from bunker.tools.reenact import reenact
from bunker.simulation.term import ONE, THREE, REVIEW


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-seed", type=int, default=2011)
    parser.add_argument("--count", type=int, default=4)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("至少一对")
    folder = ROOT / "runs" / ("排班种子对照-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir()
    print(folder, flush=True)
    model = load_responder()
    archive = ROOT / "examples/排班期限/排班前.save.json"
    with (folder / "results.jsonl").open("x", buffering=1) as results:
        for seed in range(args.first_seed, args.first_seed + args.count):
            for tag, command in (("一班", ONE), ("三班", THREE)):
                path = folder / f"{seed}-{tag}.jsonl"
                with path.open("x") as log:
                    game = Game(model, log)
                    restore(game, archive)
                    game.decision_seed = seed
                    game.record_start(MODEL_ID, MODEL_REVISION, resumed_from=archive)
                    game.turn(command)
                    for _ in range(3):
                        game.wait()
                records = [json.loads(line) for line in path.read_text().splitlines()]
                audit = verify(records)
                assert not audit.errors and not audit.limits and not any(r["event"] == "model_error" for r in records)
                replayed, _ = reenact(records)
                assert replayed.term == game.term and game.term.closed
                row = dict(seed=seed, term=tag, signed=game.term.signed, arrived=game.term.arrived,
                           objections=[n for n,v in game.term.choices.items() if v == REVIEW],
                           fallbacks=audit.fallbacks)
                results.write(json.dumps(row, ensure_ascii=False) + "\n")
                print(seed, tag, row["objections"], flush=True)


if __name__ == "__main__":
    main()
