"""在同一份 08:18 存档上进行无信与单封私信对照。"""
import argparse
from datetime import datetime
import io
import json

from after_account_log import status
from desk_shift_log import ROOT, load_rows, table
from bunker.tools.audit import minute_of, verify
from bunker.simulation.checkpoint import restore, snapshot
from bunker.simulation.game import Game
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder
from bunker.tools.reenact import deliver_trial_letter, reenact
from bunker.simulation.ticket_watch import CONSIDERED, RETURN

FOLDER = ROOT / "examples/林禾核实私信"
SAVE = FOLDER / "水渠已开工.save.json"
SOURCE = ROOT / "examples/空台记忆/保留三班.jsonl"
LABELS = ("无人来信", "一封私信")
SENDER = "档案值班员"
LIN = "林禾"
LETTER = "林禾，请回中层联班交接台，帮我核实一下上一轮交接簿上的结单记录。"
DURATION = 21


def run(folder):
    folder.mkdir()
    model = load_responder()
    for label in LABELS:
        with (folder / (label + ".jsonl")).open("x") as log:
            game = Game(model, log)
            restore(game, SAVE)
            game.record_start(MODEL_ID, MODEL_REVISION, resumed_from=SAVE)
            for _ in range(DURATION):
                game.wait()
                if label == LABELS[1] and game.clock() == "第 3 天 08:19":
                    deliver_trial_letter(game, SENDER, LIN, LETTER)
    print(folder, flush=True)


def inspect(label, base):
    rows = load_rows(FOLDER / (label + ".jsonl"))
    audit = verify(rows)
    assert not audit.errors and not audit.limits, audit.errors + audit.limits
    restored, = [r["checkpoint"] for r in rows if r["event"] == "session_restored"]
    assert restored == snapshot(base)
    assert rows[0]["decision_seed"] == 2010 and rows[0]["desk_memory"]
    assert not any(r["event"] in ("command", "model_error") for r in rows)
    assert sum(r["event"] == "tick" for r in rows) == DURATION
    expected = [] if label == LABELS[0] else [("08:19", SENDER, LIN, LETTER)]
    for kind in ("trial_private_letter", "resident_message"):
        actual = [(r["time"][-5:], r["sender"], r["recipient"], r["text"])
                  for r in rows if r["event"] == kind]
        assert actual == expected
    game, _ = reenact(rows)
    assert game.clock() == "第 3 天 08:39"
    memory = game.ticket_watch.clear_memory[LIN]
    assert not memory["pending"]
    before = base.world.people[LIN].observations
    notes = game.world.people[LIN].observations[len(before):]
    assert notes.count(CONSIDERED) == len(expected)
    assert not any(LETTER in m["text"] for m in game.mayor_mail)
    assert all(not any(LETTER in note for note in p.observations)
               for n,p in game.world.people.items() if n not in (LIN, SENDER))
    timeline = {}
    def add(row, line):
        timeline.setdefault(row["time"][-5:], []).append(f"#{row['seq']} {line}")
    opportunities = trips = 0
    inputs = {r["seq"]: r for r in rows if r["event"] == "action_input"}
    for r in rows:
        if r["event"] == "resident_message":
            add(r, f"{r['sender']} → {r['recipient']}　{r['text']}")
        if r.get("resident") != LIN:
            continue
        if r["event"] == "resident_decision":
            view = json.loads(inputs[r["input_seq"]]["messages"][-1]["content"])
            assert view["可选行动"] == r["options"]
            if RETURN in r["options"]:
                opportunities += 1
                assert LETTER in view["工作"] and SENDER in view["工作"]
                assert "08:16亲眼看过交接簿" in view["工作"]
            fallback = f"（回退为{r['action']}）" if r["fallback"] else ""
            add(r, f"{view['地点']}。可选「{'／'.join(r['options'])}」，原答「{r['raw']}」{fallback}")
        if r["event"] == "ticket_action":
            trips += r["action"] == RETURN
            add(r, r["text"])
        if r["event"] == "desk_sighting":
            add(r, r["text"])
    assert opportunities == len(expected) and trips <= opportunities
    return timeline, status(game, LIN), trips, opportunities, rows[0]


def report():
    base = Game(None, io.StringIO())
    restore(base, SAVE)
    start, _ = reenact(load_rows(SOURCE), until_minute=minute_of("第 3 天 08:18") - minute_of("第 1 天 13:05"))
    assert snapshot(base) == snapshot(start)
    assert base.ticket_watch.home_work[LIN] == base.minutes
    assert base.ticket_watch.clear_memory[LIN] == {"minute":base.minutes-2,"pending":[]}
    a,b = (inspect(label,base) for label in LABELS)
    assert a[4] == b[4]
    yield "# 林禾在水渠收到一封核实信"
    yield ""
    yield ("两局从[同一份 08:18 存档](水渠已开工.save.json)恢复。林禾 08:16 亲眼见到六张单都已办结，"
           "08:18 在中层水渠登记开工。沿用本机 Qwen2.5-1.5B 和行动种子 2010，市长等候到 08:39。"
           "有信局在 08:19 经居民私信渠道投递一次，发件人、收件人和正文由试验指定。林禾的每次行动由模型选择。")
    yield ""
    yield from table(("时间", *LABELS), ([t, *("\n".join(c[0].get(t,[])) or "无新收件或行动，继续当班" for c in (a,b))]
                     for t in sorted(a[0].keys() | b[0].keys())))
    yield ""
    yield from table(("截至 08:39", *LABELS), (
        ("回台选项出现次数", str(a[3]), str(b[3])),
        ("实际回台次数", str(a[2]), str(b[2])),
        ("岗位", a[1], b[1])))
    yield ""
    yield "[无人来信原始日志](无人来信.jsonl) · [一封私信原始日志](一封私信.jsonl)"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    if parser.parse_args().live:
        run(ROOT / "runs" / ("林禾核实私信-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")))
    else:
        print("\n".join(report()))
