"""At 13:13, independently vary the foreman's energy, concern and directed trust."""
import argparse
from datetime import datetime
from itertools import product
import json
from pathlib import Path

from reader_report import ROOT
from bunker.tools.audit import verify
from bunker.simulation.checkpoint import restore_data, snapshot
from bunker.simulation.game import Game
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder
from bunker.tools.reenact import reenact
from bunker.tools.replay import read_events
from bunker.simulation.world import READER, SHIRLEY


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=32)
    parser.add_argument("--first-seed", type=int, default=3000)
    parser.add_argument("--log-dir", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("至少一组")
    base = ROOT / "examples" / "领班来信" / "上报.jsonl"
    with base.open() as source:
        original, _ = reenact(list(read_events(source)), until_minute=8)
    state = snapshot(original)
    assert original.pending_reader_inquiry is not None
    out = args.log_dir / ("领班三属性-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    out.mkdir(parents=True)
    print(out, flush=True)
    model = load_responder()
    with (out / "results.jsonl").open("x", buffering=1) as results:
        for seed in range(args.first_seed, args.first_seed + args.seeds):
            decision_seeds = set()
            for energy, concern, trust in product((25, 85), (15, 85), (15, 85)):
                name = f"{seed}-{energy}-{concern}-{trust}.jsonl"
                with (out / name).open("x") as log:
                    game = Game(model, log)
                    restore_data(game, state)
                    resident = game.world.people[READER]
                    resident.energy, resident.concern, resident.trust[SHIRLEY] = energy, concern, trust
                    game.decision_seed = seed
                    game.record_start(MODEL_ID, MODEL_REVISION, resumed_from="同一封已投递私信，替换领班属性")
                    game.wait()
                with (out / name).open() as trace:
                    records = list(read_events(trace))
                assert not any(r["event"] == "model_error" for r in records)
                (decision,) = [r for r in records if r.get("occasion") == "处理雪莉的核实来信"]
                decision_seeds.add(decision["seed"])
                _, metrics = reenact(records)
                assert metrics["model_calls"] == 1 and not verify(records).errors
                row = dict(
                    seed=seed,
                    energy=energy,
                    concern=concern,
                    trust=trust,
                    action=decision["action"],
                    raw=decision["raw"],
                    fallback=decision["fallback"],
                    decision_seed=decision["seed"],
                    file=name,
                )
                results.write(json.dumps(row, ensure_ascii=False) + "\n")
            assert len(decision_seeds) == 1
            if (seed - args.first_seed + 1) % 16 == 0:
                print(f"完成 {seed-args.first_seed+1} 组，每组八局。", flush=True)


if __name__ == "__main__":
    main()
