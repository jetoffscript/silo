"""重演同档两局，把交接、首笔工作与市长来信按时间并排打印。"""
from collections import defaultdict
from html import escape
import io

from night_reply_log import load_rows
from reader_report import ROOT
from bunker.tools.audit import verify
from bunker.simulation.checkpoint import restore, snapshot
from bunker.simulation.desk_shift import HOME
from bunker.simulation.game import Game
from bunker.simulation.night import DESK
from bunker.simulation.night_reply import local_answer
from bunker.tools.reenact import outcomes, reenact
from bunker.simulation.revision import AMEND, RETAIN
from bunker.simulation.world import ROSTER

OLD = ROOT / "examples/正式改签"
FOLDER = ROOT / "examples/交接开工"
BRANCHES = ("更正一班", "保留三班")


def table(headers, rows):
    yield "| " + " | ".join(headers) + " |"
    yield "| " + " | ".join("---" for _ in headers) + " |"
    for row in rows:
        yield "| " + " | ".join(escape(cell).replace("|", "&#124;").replace("\n", "<br>") for cell in row) + " |"


def column(label, command, base):
    rows = load_rows(FOLDER / f"{label}.jsonl")
    audit = verify(rows)
    assert not audit.errors and not audit.limits, audit.errors + audit.limits
    assert not any(r["event"] == "model_error" for r in rows)
    game, _ = reenact(rows)
    assert next(r["checkpoint"] for r in rows if r["event"] == "session_restored") == base
    assert [r["command"] for r in rows if r["event"] == "command"] == [command]
    assert game.desk_shift.phase == 3 and game.clock() == "第 3 天 08:03"
    old_rows = load_rows(OLD / f"{label}.jsonl")
    assert outcomes(old_rows) == outcomes([r for r in rows if r["time"] <= "第 3 天 08:00"])
    people, mail, jobs, seeds = defaultdict(list), defaultdict(list), defaultdict(list), {}
    entries, signed = {}, {}
    for r in rows:
        event, time = r["event"], r["time"]
        prefix = f"#{r['seq']} "
        if event == "world_report" and r["recipient"] == "市长":
            mail[time].append(prefix + r["sender"] + " → 市长　" + r["text"])
        if time < "第 3 天 08:01":
            continue
        if event == "resident_decision":
            name = r["resident"]
            seeds[time, name, r["occasion"]] = r["seed"]
            detail = r["action"]
            if r["raw"] != r["action"]:
                detail += f"（原答「{r['raw']}」，{'回退' if r['fallback'] else '按同义动作登记'}）"
            people[name].append(time[-5:] + " " + prefix + detail)
        elif event == "desk_return":
            people[r["resident"]].append(prefix + "回到" + r["location"])
        elif event == "desk_claim":
            signed[r["owner"]] = r["resident"]
        elif event == "work_entry":
            name = r["resident"]
            entries[name] = r["assignment"]
            jobs[r["location"]].append(prefix + name + " · " + r["action"])
    assert signed == game.desk_shift.claims and entries == game.desk_shift.working
    assert len(set(signed.values())) == len(signed)
    assert all(a == HOME or signed.get(a) == n for n,a in entries.items())
    paper = {n: game.revision.document(game, n) + local_answer(game, n) for n in game.term.crew}
    info = tuple(rows[0][key] for key in ("model", "backend", "revision", "decision_seed", "rules_digest", "action_format"))
    return game, info, seeds, people, jobs, mail, paper


def comparison():
    start = Game(None, io.StringIO())
    restore(start, OLD / "收到改签询问.save.json")
    left, right = [column(label, cmd, snapshot(start)) for label, cmd in zip(BRANCHES, (AMEND, RETAIN))]
    assert left[1] == right[1] and left[1][3] == 2010
    assert all(left[2][k] == right[2][k] for k in left[2].keys() & right[2].keys())
    assert left[0].revision.attendance == right[0].revision.attendance
    crew = start.term.crew
    yield "# 第三班交接与开工"
    yield ""
    yield ("两局均从第二天 20:16 的[改签询问存档](../正式改签/收到改签询问.save.json)启动，"
           f"本机模型 {left[1][0]}，行动种子 2010。市长只办一次改签。08:00 以前的行动和来信均与上次对应分支一致。")
    yield ""
    yield "## 交接台与原岗"
    yield ""
    yield "08:00 两局均为六人到交接台、顾言到原岗。第二班到台的人各带一份具名交接单。签领后仍可暂缓开工，首条具名工作记录见下一张表。"
    yield ""
    yield from table(("居民", *BRANCHES), ([n, *("\n".join(c[3][n]) or "无交接动作" for c in (left,right))] for n in crew))
    yield ""
    yield "## 08:03 的岗位工作簿"
    yield ""
    yield from table(("岗位", *BRANCHES), ([p, *("\n".join(c[4][p]) or "本轮值组无人登记" for c in (left,right))]
                     for p in dict.fromkeys([DESK, *(ROSTER[n]["地点"] for n in crew)])))
    yield ""
    yield "## 市长收到的原信"
    yield ""
    yield from table(("送达时间", *BRANCHES), ([t, *("\n".join(c[5][t]) or "—" for c in (left,right))]
                     for t in sorted(left[5].keys() | right[5].keys())))
    yield ""
    yield "## 居民手里的排班单和夜班答复"
    yield ""
    yield "下表列出各人决策时可引用的正式排班和市长夜班答复来源。第三班前的核实往来与实际送入模型的个人经历可在原始日志按上表序号追查。"
    yield ""
    yield from table(("居民", *BRANCHES), ([n, left[6][n], right[6][n]] for n in crew))
    yield ""
    yield "[更正一班原始日志](更正一班.jsonl) · [保留三班原始日志](保留三班.jsonl)"


if __name__ == "__main__":
    print("\n".join(comparison()))
