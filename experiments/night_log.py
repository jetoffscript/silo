"""离线重演同档的两个夜班，将实际投递与点名逐项并排。"""
import argparse
import io
from pathlib import Path
from collections import defaultdict
from html import escape

from reader_report import ROOT
from bunker.tools.audit import verify
from bunker.simulation.checkpoint import restore, restore_data, snapshot
from bunker.simulation.game import Game
from bunker.tools.reenact import reenact
from bunker.tools.replay import read_events
from bunker.simulation.term import ONE, THREE

FOLDER = ROOT / "examples/夜班"
ARCHIVE = ROOT / "examples/排班期限/排班前.save.json"


def compare(folder=FOLDER):
    base = Game(None, io.StringIO())
    restore(base, ARCHIVE)
    setup = snapshot(base)
    headers = []
    draws = {}
    columns = []
    totals = []
    summaries = []
    for tag, command in (("一班", ONE), ("三班", THREE)):
        with (folder / f"{tag}.jsonl").open() as f:
            rows = list(read_events(f))
        audit = verify(rows)
        assert not audit.errors and not audit.limits, (audit.errors, audit.limits)
        assert not any(r["event"] == "model_error" for r in rows)
        restored, = [r for r in rows if r["event"] == "session_restored"]
        restore_data(base, restored["checkpoint"])
        assert snapshot(base) == setup
        assert [r["command"] for r in rows if r["event"] == "command"] == [command]
        start = rows[0]
        headers.append([start[k] for k in ("model","revision","backend","rules_digest","decision_seed")])
        assert headers[0] == headers[-1]
        g, metrics = reenact(rows)
        assert g.night.done and set(g.night.attendance) == set(g.term.crew)
        cells = defaultdict(list)
        private, received = [], []
        night_fallbacks = 0
        for r in rows:
            event = r["event"]
            when = r["time"]
            section = None
            if event == "resident_decision" and "raw" in r:
                key = (when, r["resident"], r["occasion"])
                assert draws.setdefault(key, r.get("seed")) == r.get("seed")
                if when >= "第 2 天 19:45":
                    night_fallbacks += int(r["fallback"])
                    section = ("居民选择",r["resident"])
                    value = r["occasion"] + " · " + r["action"]
                    if r["fallback"]:
                        if start.get("night_rules") == 2:
                            value += "（输出未匹配可选行动，使用回退；原文见同号 JSONL）"
                        else:
                            value += "（模型原文「" + r["raw"] + "」，使用回退）"
            elif event == "night_plan":
                section = ("本人待办", r["resident"])
                when_due = base.clock(r["due"] - base.minutes) if r["due"] is not None else "不留待办"
                value = f'{r["duty"]}。{r["action"]} · {when_due}'
            elif event == "resident_message" and when >= "第 2 天 19:45":
                private.append(f'{when.split()[-1]} {r["sender"]} → {r["recipient"]}')
                section = ("私信实投", r["sender"])
                value = f'{r["sender"]} → {r["recipient"]}　{r["text"]}'
            elif event == "night_attendance":
                section = ("实际点名",r["resident"])
                value = r["action"] + (" · " + r["location"] if r["location"] else " · 地点未确认")
            elif event == "world_report":
                if when >= "第 2 天 19:45":
                    received.append(f'{when.split()[-1]} {r["sender"]}（{r["source"]}）')
                section = ("市长收件",r["sender"])
                value = r["text"]
            if section:
                cells[(when,*section)].append(f'#{r["seq"]}　' + escape(value).replace("|","&#124;").replace("\n"," "))
        north = [r["text"] for r in rows if r.get("source") == "夜班晨报"]
        assert north == [g.night.register_text()]
        summaries.append((private,received))
        columns.append(cells)
        totals.append((metrics["model_calls"],audit.fallbacks,night_fallbacks))
    yield "# 首班点名后的夜班"
    yield ""
    yield f"两局均从{base.clock()}的同一存档开始，用同一版本的本机 Qwen2.5-1.5B、同一套规则及存档种子 {base.decision_seed}。每局只下了一道排班令，随后等到第三天 06:00。"
    yield ""
    yield "按时间并排。行内编号对应本列的 JSONL 事件。市长在游戏中能读到「市长收件」各行；其余行供开发时核对。两边的地点选项相同，联班期满也可以自行到交接台候班。"
    yield ""
    if start.get("night_rules") == 2:
        yield "| 首班结束以后 | 只试行一班 | 延长至三班 |"
        yield "| --- | --- | --- |"
        for i, label in enumerate(("居民之间实际投递", "寄给市长")):
            left, right = ("<br>".join(summary[i]) or "无" for summary in summaries)
            yield f"| {label} | {left} | {right} |"
        yield ""
    yield "| 时刻 | 记录 | 只试行一班 | 延长至三班 |"
    yield "| --- | --- | --- | --- |"
    order = ["本人待办","居民选择","私信实投","实际点名","市长收件"]
    keys = columns[0].keys() | columns[1].keys()
    for key in sorted(keys,key=lambda k:(k[0],order.index(k[1]),list(base.world.people).index(k[2]))):
        when, kind, who = key
        left, right = ("<br>".join(c.get(key,())) or "—" for c in columns)
        yield f"| {when} | {kind} · {who} | {left} | {right} |"
    yield ""
    for tag, (calls, fallbacks, night) in zip(("一班","三班"),totals):
        yield f"- {tag}全程 {calls} 次模型调用，{fallbacks} 次输出回退，其中首班点名之后 {night} 次。"

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=FOLDER)
    print("\n".join(compare(parser.parse_args().folder)))
