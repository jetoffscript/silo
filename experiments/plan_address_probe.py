from pathlib import Path
import sys, io, json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker.agents.inference import load_responder
from bunker.simulation.game import Game

model = load_responder()
path = Path("examples/私人待办/明确对象-改后.jsonl")
with path.open("w") as f:
    for seed in range(2010, 2018):
        g = Game(model, f, free_contact=True, personal_plans=True, decision_seed=seed)
        n = "林禾"
        g.world.private_message("农场值班员", n, "我明早八点在水渠。你今天发现哪两处记录不一致？明早请写信告诉我，我拿原件过来核对。", "实验起点")
        g.world.people[n].observations.append("我今天看到水渠东口和西口两份记录的日期相差一天。")
        g.emit("probe_seed", seed=seed)
        g.plans.form(g, n)
        for minute in range(1, 2881):
            g.minutes = minute
            if g.plans.pending:
                g.plans.step(g)
        g.emit("probe_end", pending=g.plans.pending)
