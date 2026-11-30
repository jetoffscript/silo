"""从询问改签的同一存档，离线核对签发、投递、核实和次晨点名。"""
import io
from collections import defaultdict
from html import escape

from night_reply_log import load_rows
from reader_report import ROOT
from bunker.tools.audit import minute_of, verify
from bunker.simulation.checkpoint import restore, snapshot
from bunker.simulation.game import Game
from bunker.simulation.night import roll_text
from bunker.tools.reenact import reenact
from bunker.simulation.revision import AMEND, COPY, RETAIN

FOLDER = ROOT / "examples/正式改签"
ARCHIVE = FOLDER / "收到改签询问.save.json"
SOURCE = ROOT / "examples/市长夜班答复/一班.jsonl"


def comparison():
    original = load_rows(SOURCE)
    question = next(r for r in original if r.get("source") == "夜班核实" and "需要改签纸面排班单吗" in r["text"])
    when = question["time"]
    start, _ = reenact(original, until_minute=minute_of(when) - minute_of("第 1 天 13:05"))
    base = Game(None,io.StringIO())
    restore(base, ARCHIVE)
    assert snapshot(base) == snapshot(start) and start.clock() == when
    old_roll = start.night.attendance
    columns, totals, settings, draws = [], [], [], {}
    for tag, decision in (("更正一班",AMEND),("保留三班",RETAIN)):
        rows = load_rows(FOLDER / f"{tag}.jsonl")
        audit = verify(rows)
        assert not audit.errors and not audit.limits and not any(r["event"] == "model_error" for r in rows)
        replayed, stats = reenact(rows)
        assert replayed.night.attendance == old_roll
        assert replayed.revision.decision == decision and replayed.clock() == "第 3 天 08:00"
        restored, = [r for r in rows if r["event"] == "session_restored"]
        assert restored["checkpoint"] == snapshot(base)
        assert [r["command"] for r in rows if r["event"] == "command"] == [decision]
        settings.append([rows[0][k] for k in ("model","backend","revision","decision_seed","rules_digest","action_format")])
        assert settings[0] == settings[-1]
        delivered, attendance, cells = [], {}, defaultdict(list)
        for r in rows:
            kind = r["event"]
            if kind == "action_input":
                if COPY in r["messages"][-1]["content"] and r["resident"] not in delivered:
                    # An indirect recipient can only cite a copy after real peer contact.
                    assert any(e["event"] == "resident_message" and e["recipient"] == r["resident"]
                               and COPY in e["text"] for e in rows[:r["seq"]-1])
                continue
            if kind == "revision_registered":
                line = r["text"]
            elif kind in ("delivered","resident_message","world_report"):
                if kind == "delivered":
                    assert r["kind"] == "revision_copy" and r["text"] == COPY and r["sender"] == "市长"
                    delivered.append(r["recipient"])
                line = f'{r["sender"]} → {r["recipient"]}　{r["text"]}'
            elif kind == "resident_decision" and "raw" in r:
                key = (r["time"],r["resident"],r["occasion"])
                assert draws.setdefault(key,r.get("seed")) == r.get("seed")
                line = f'{r["resident"]} · {r["occasion"]} · {r["action"]}'
                if r["fallback"]:
                    line += "（输出未匹配可选行动，使用回退）"
            elif kind == "third_attendance":
                assert r["resident"] not in attendance
                attendance[r["resident"]] = r["action"]
                line = f'{r["resident"]} · {r["action"]} · {r["location"] or "地点未确认"}'
            else:
                continue
            cells[r["time"]].append(f'#{r["seq"]}　'+escape(line).replace("|","&#124;"))
        assert delivered == replayed.revision.delivered == (base.term.crew if decision == AMEND else [])
        assert set(attendance) == set(base.term.crew) and attendance == replayed.revision.attendance
        assert replayed.mayor_mail[-1]["text"] == roll_text("第三班",attendance)
        columns.append(cells)
        totals.append((tag,stats["model_calls"],audit.fallbacks))
    yield "# 正式改签与维持原单"
    yield ""
    yield f"两局均从{when}开始。季师傅和阿岚刚来信询问是否需要改签，20:00 的第二班点名已结束。同一存档、同一版本本机 Qwen、种子 {base.decision_seed}，每局只登记一次市长决定。"
    yield ""
    yield "更正单寄到原轮值人员的个人信箱。保留三班沿用原件。表中列出实际投递、居民原始选择所对应的行动、公共回执和第三班点名，编号可在各列的原始日志中查找。"
    yield ""
    yield "| 时间 | 签发一班更正单 | 保留原来的三班 |"
    yield "| --- | --- | --- |"
    for time in sorted(columns[0].keys() | columns[1].keys(),key=minute_of):
        left, right = ("<br>".join(c.get(time,())) or "—" for c in columns)
        yield f"| {time} | {left} | {right} |"
    yield ""
    for tag, calls, fallbacks in totals:
        yield f"- {tag}有 {calls} 次模型调用，{fallbacks} 次输出回退。"

if __name__ == "__main__":
    print("\n".join(comparison()))
