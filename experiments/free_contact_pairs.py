"""同一班前快照，十二对种子，两部门的开关通信对照。"""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bunker.simulation.checkpoint import restore_data, snapshot
from bunker.simulation.duty_site import SITES
from bunker.simulation.game import Game
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder
from bunker.tools.reenact import reenact
from bunker.tools.replay import read_events

DIR = ROOT / "examples" / "自主通信"
SAVE = DIR / "共同起点.json"
SEEDS = range(2010, 2022)


def run(model, saved, department, seed, enabled):
    log = io.StringIO()
    game = Game(model, log, decision_priorities=False, threaded_replies=False, work_accounts=False)
    restore_data(game, saved)
    game.decision_seed = seed
    game.pump.department = department
    game.contact.enabled = enabled
    game.record_start(MODEL_ID, MODEL_REVISION, resumed_from=SAVE.name)
    game.emit("pair_origin", sha256=hashlib.sha256(SAVE.read_bytes()).hexdigest())
    for _ in range(12):
        game.wait()
    records = list(read_events(io.StringIO(log.getvalue())))
    if any(r["event"] == "model_error" for r in records):
        raise RuntimeError("本地模型出错，请查看运行环境。")
    replayed, _ = reenact(records)
    assert snapshot(replayed) == snapshot(game)
    restore_data(Game(model, io.StringIO()), snapshot(game))
    return log.getvalue().encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DIR)
    args = parser.parse_args()
    saved = json.loads(SAVE.read_text())
    model = load_responder()
    args.out.mkdir(parents=True, exist_ok=True)
    for seed in SEEDS:
        for department in SITES:
            for enabled in (False, True):
                mode = "开" if enabled else "关"
                raw = run(model, saved, department, seed, enabled)
                path = args.out / f"{seed}-{department}-{mode}.jsonl.gz"
                with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
                    temp.write(gzip.compress(raw, mtime=0))
                Path(temp.name).replace(path)
                print(path.name, flush=True)


if __name__ == "__main__":
    main()
