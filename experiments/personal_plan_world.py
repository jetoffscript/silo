"""在两份独立开局各放一条私人见闻，市长等待完整两天。"""
import gzip
import io
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bunker.tools.audit import verify
from bunker.simulation.checkpoint import snapshot
from bunker.simulation.game import Game
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder
from bunker.tools.reenact import reenact
from bunker.tools.replay import read_events


def main():
    model = load_responder()
    cases = {"林禾": "今天水渠的两份水位记录相差一格，尚未查明哪份正确。", "陈冬": "今天工具柜的钥匙交接簿有两行笔迹相同，日期却相差一天。"}
    for name, fact in cases.items():
        path = ROOT / "examples/私人待办" / (name + "-完整两天.jsonl.gz")
        with gzip.open(path, "wt", encoding="utf-8") as log:
            game = Game(
                model,
                log,
                personal_plans=True,
                free_contact=True,
                receipt_followup=True,
                receipt_copy=True,
                decision_seed=2010,
            )
            game.world.people[name].observations.append(fact)
            game.record_start(MODEL_ID, MODEL_REVISION, resumed_from="加入单人见闻的起点")
            for _ in range(2880):
                game.wait()
        with gzip.open(path, "rt") as src:
            rows = list(read_events(src))
        assert not any(e["event"] in ("command", "model_error") for e in rows)
        audit = verify(rows)
        assert not (audit.errors or audit.limits), (audit.errors, audit.limits)
        replayed, _ = reenact(rows)
        assert snapshot(replayed) == snapshot(game)
        print(name, game.clock(), flush=True)


if __name__ == "__main__":
    main()
