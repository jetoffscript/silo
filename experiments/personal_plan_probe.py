"""两天的个人待办模块实验，仅运行待办时钟，实际调用本地模型。"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bunker.simulation.game import Game
from bunker.agents.inference import load_responder, MODEL_ID, MODEL_REVISION


def run():
    model = load_responder()
    for name, fact in (("林禾", "今天水渠的两份水位记录相差一格，尚未查明哪份正确。"), ("陈冬", "今天工具柜的钥匙交接簿有两行笔迹相同，日期却相差一天。")):
        for seed in (2010, 2011, 2012, 2013):
            probe(model, name, fact, seed)


def probe(model, name, fact, seed):
    path = ROOT / "examples/私人待办" / (name + f"-{seed}.jsonl")
    with path.open("w") as out:
        g = Game(model, out, decision_seed=seed, personal_plans=True, free_contact=True)
        g.record_start(MODEL_ID, MODEL_REVISION)
        g.world.people[name].observations.append(fact)
        g.emit("probe_observation", resident=name, text=fact)
        for minute in range(1, 2881):
            g.minutes = minute
            g.plans.step(g)
        g.emit("probe_end", mode="仅推进私人待办；不运行全世界值班与一般通信", pending=g.plans.pending)


if __name__ == "__main__":
    run()
