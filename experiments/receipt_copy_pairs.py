"""从同一 20:08 缺签存档配对续班，保留未删节的输入与实际账本。"""
import argparse
import gzip
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bunker.tools.audit import verify
from bunker.simulation.checkpoint import restore, snapshot, restore_data
from bunker.simulation.game import Game
from bunker.agents.inference import load_responder, MODEL_ID, MODEL_REVISION
from bunker.tools.reenact import reenact
from bunker.tools.replay import read_events
from io import StringIO

OUT = ROOT / "examples/缺签回执"
SAVE = OUT / "20时08分.save.json"
SEEDS = (2010, 2011)


def run(model, seed, copy):
    path = OUT / f'{seed}-{"留副本" if copy else "照常"}.jsonl.gz'
    with gzip.open(path, "wt", encoding="utf-8") as stream:
        game = Game(model, stream, receipt_followup=True, receipt_copy=copy)
        restore(game, SAVE)
        game.decision_seed = seed
        game.record_start(MODEL_ID, MODEL_REVISION, resumed_from=SAVE.name)
        end = game.revision.roll_at(game) + 720
        while game.minutes < end:
            game.wait()
            if game.minutes % 120 == 0:
                print(seed, copy, game.clock(), flush=True)
    with gzip.open(path, "rt") as stream:
        rows = list(read_events(stream))
    assert not any(e["event"] in ("model_error", "command") for e in rows)
    audit = verify(rows)
    assert not (audit.errors or audit.limits), (audit.errors, audit.limits)
    replayed, _ = reenact(rows)
    assert snapshot(replayed) == snapshot(game)
    restore_data(Game(model, StringIO()), snapshot(game))
    print(path.name, "复核完成", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", nargs="+", type=int, default=SEEDS)
    args = parser.parse_args()
    model = load_responder()
    for seed in args.seeds:
        for copy in (False, True):
            run(model, seed, copy)
