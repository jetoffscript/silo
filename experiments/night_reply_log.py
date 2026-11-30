"""核对农场首封核实信的分支存档，并排显示实际投递、点名和市长收件。"""
import io
import json
from collections import defaultdict
from html import escape

from reader_report import ROOT
from bunker.tools.audit import minute_of, verify
from bunker.simulation.checkpoint import restore, snapshot
from bunker.simulation.game import Game
from bunker.tools.reenact import reenact
from bunker.tools.replay import read_events
from bunker.simulation.term import THREE
from bunker.simulation.world import WORKER

FOLDER = ROOT / "examples/市长夜班答复"
ARCHIVE = FOLDER / "农场首封核实信.save.json"
SOURCE = ROOT / "examples/个人交接/三班.jsonl"


def load_rows(path):
    with path.open() as stream:
        return list(read_events(stream))


def comparison():
    original = load_rows(SOURCE)
    first = next(r for r in original if r.get("source") == "夜班核实"
                 and r.get("sender") == WORKER and r.get("recipient") == "市长")
    minute = minute_of(first["time"]) - minute_of("第 1 天 13:05")
    from_tape, _ = reenact(original, until_minute=minute)
    base = Game(None, io.StringIO())
    restore(base, ARCHIVE)
    start = snapshot(base)
    assert start == snapshot(from_tape) and base.term.command == THREE
    assert tuple(base.reports[-1]) == (WORKER, first["text"])
    initial_settings = None
    cells = []
    metrics = []
    draws = {}
    for tag, body in (("一班", "按原约定只试一班。"), ("三班", "继续三班。")):
        rows = load_rows(FOLDER / f"{tag}.jsonl")
        check = verify(rows)
        assert not check.errors and not check.limits and not any(r["event"] == "model_error" for r in rows)
        game, counts = reenact(rows)
        assert game.night.done and game.term.command == THREE
        assert game.clock() == "第 3 天 06:00" and set(game.night.attendance) == set(game.term.crew)
        restored, = [r for r in rows if r["event"] == "session_restored"]
        assert restored["checkpoint"] == start
        assert [r["command"] for r in rows if r["event"] == "command"] == [f"给{WORKER}：{body}"]
        delivery, = [r for r in rows if r["event"] == "delivered"]
        assert (delivery["time"],delivery["sender"],delivery["recipient"],delivery["text"]) == (first["time"],"市长",WORKER,body)
        settings = [rows[0][k] for k in ("decision_seed","rules_digest","model","revision","backend","action_format")]
        if initial_settings is not None:
            assert initial_settings == settings
        initial_settings = settings
        known = set()
        column = defaultdict(list)
        for r in rows:
            kind = r["event"]
            line = None
            if kind in {"delivered","resident_message","reply","world_report"}:
                sender, target = r["sender"], r["recipient"]
                line = f'{sender} → {target}　{r["text"]}'
                if kind == "delivered":
                    known.add(target)
                elif kind == "resident_message" and f"「{body}」" in r["text"]:
                    assert sender in known
                    known.add(target)
                elif target == "市长" and f"「{body}」" in r["text"]:
                    assert sender in known
            elif kind == "action_input":
                view = json.loads(r["messages"][-1]["content"])
                if body in r["messages"][-1]["content"]:
                    assert r["resident"] in known
                if "第二班点名" in r["messages"][0]["content"]:
                    assert (body in view["工作"]) == (r["resident"] in known)
            elif kind == "resident_decision" and "raw" in r:
                key = r["time"],r["resident"],r["occasion"]
                assert draws.setdefault(key, r.get("seed")) == r.get("seed")
                if r["occasion"] == "是否转告市长排班答复" or r["fallback"]:
                    line = f'{r["resident"]} · {r["occasion"]} · {r["action"]}' + ("（输出回退）" if r["fallback"] else "")
            elif kind == "night_attendance":
                line = f'{r["resident"]}　{r["action"]}　{r["location"] or "未确认"}'
            if line:
                column[r["time"]].append(f'#{r["seq"]}　' + escape(line).replace("|","&#124;"))
        assert known == set(game.night.answers)
        cells.append(column)
        metrics.append((tag,counts["model_calls"],check.fallbacks))
    yield "# 给农场值班员的两种私下答复"
    yield ""
    yield f"共同起点为{first['time']}，原三班日志 #{first['seq']}。农场值班员 → 市长：“{first['text']}”"
    yield ""
    yield "同档、同一份三班排班单、本机 Qwen2.5-1.5B、种子 2010。市长各发一封私信后等到天亮。居民之间的私信可在开发日志中查看。市长在游戏中只能读到寄给自己的内容。"
    yield ""
    yield "| 时刻 | 市长只回「按原约定只试一班」 | 市长只回「继续三班」 |"
    yield "| --- | --- | --- |"
    for when in sorted(set(cells[0]) | set(cells[1]), key=minute_of):
        a,b = ("<br>".join(c.get(when, ())) or "—" for c in cells)
        yield f"| {when} | {a} | {b} |"
    yield ""
    for tag,count,fallback in metrics:
        yield f"- {tag}答复分支重演了 {count} 次模型调用，{fallback} 次采用回退。"

if __name__ == "__main__":
    print("\n".join(comparison()))
