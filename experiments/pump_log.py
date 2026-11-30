"""重演机械部两局，核对现场工时，并排打印居民可见的信息和市长原信。"""
import argparse
from collections import defaultdict
import io

from desk_shift_log import ROOT, load_rows, table
from bunker.tools.audit import minute_of, verify
from bunker.simulation.checkpoint import restore, snapshot
from bunker.simulation.game import Game
from bunker.simulation.pump_round import PUMP
from bunker.tools.reenact import outcomes, reenact
from bunker.simulation.term import ONE, THREE

FOLDER = ROOT / "examples/机械部限时巡检"
PROGRESS = ROOT / "examples/巡检进度通报"
ASSIGNMENT = ROOT / "examples/巡检接手通报"
KIT = ROOT / "examples/夜班器材交接"
PREVIOUS = {PROGRESS: FOLDER, ASSIGNMENT: PROGRESS, KIT: ASSIGNMENT}
SAVE = ROOT / "examples/排班期限/排班前.save.json"
LABELS = ("一班", "三班")


def column(label, command, initial, folder):
    rows = load_rows(folder / f"{label}.jsonl")
    result = verify(rows)
    assert not (result.errors or result.limits), result.errors + result.limits
    assert not any(r["event"] == "model_error" for r in rows)
    game, _ = reenact(rows)
    assert game.clock() == "第 2 天 20:12" and game.pump.closed
    assert [r["checkpoint"] for r in rows if r["event"] == "session_restored"] == [initial]
    assert [r["command"] for r in rows if r["event"] == "command"] == [command]
    dispatch, = [r for r in rows if r["event"] == "pump_open"]
    settings = tuple(rows[0][k] for k in ("model","revision","backend","decision_seed","rules_digest","action_format"))
    assert settings[3] == 2010
    draws = {}
    activity, inbox = defaultdict(list), defaultdict(list)
    risks, concerns, help_calls, requests = [], [], [], []
    if folder != FOLDER:
        old = load_rows(PREVIOUS[folder] / f"{label}.jsonl")
        def through_first_signature(records):
            index = next(i for i,r in enumerate(records) if r["event"] == "pump_entry")
            return outcomes(records[:index+1])
        assert through_first_signature(old) == through_first_signature(rows)
        assert rows[0]["pump_progress"]
        if folder in (ASSIGNMENT, KIT):
            assert rows[0]["pump_assignment"]
            verify_assignment_order(rows)
    if folder == KIT:
        verify_kit(rows)
    starts = {}
    views = {}
    for r in rows:
        event, t = r["event"], r["time"][-5:]
        prefix = f"#{r['seq']} "
        who = r.get("resident", "")
        if event == "world_report" and r["recipient"] == "市长":
            inbox[t].append(prefix + r["sender"] + " → 市长　" + r["text"])
        if event == "night_attendance" and who in dispatch["recipients"]:
            activity[t].append(prefix + who + "第二班点名：" + r["action"] + "。")
        elif event == "pump_open":
            activity[t].append(prefix + "机械部 → " + "、".join(r["recipients"]) + "　" + r["text"])
        elif event == "pump_view":
            views[who,t] = r
            if r["risk"]:
                risks.append((t, who))
        elif event == "resident_decision" and r.get("occasion") == "签后通报巡检进度":
            draws[t,who,r["occasion"]] = r["seed"]
            detail = f"原答「{r['raw']}」" + (f"，回退为「{r['action']}」" if r["fallback"] else "")
            activity[t].append(prefix + f"{who}决定是否通报进度。{detail}。")
        elif event == "resident_decision" and r.get("occasion") == "泵房限时巡检":
            draws[t,who,r["occasion"]] = r["seed"]
            v = views[who,t]
            slack = v["slack"]
            margin = f"比截止晚 {-slack} 分钟" if slack < 0 else f"距截止余 {slack} 分钟"
            detail = f"原答「{r['raw']}」" + (f"，回退为「{r['action']}」" if r["fallback"] else "")
            activity[t].append(prefix + f"{who}在{v['location']}。{v['evidence'].rstrip('。')}。按个人进度估计{margin}。{detail}。")
        elif event in ("kit_posted", "kit_start", "kit_signed", "kit_interrupted"):
            activity[t].append(prefix + r["text"])
        elif r.get("occasion") == "第二班器材交接":
            draws[t,who,r["occasion"]] = r["seed"]
            activity[t].append(prefix + f"{who}在交接台选择「{r['action']}」（原答「{r['raw']}」）。")
        elif event == "pump_depart":
            activity[t].append(prefix + who + "从" + r["origin"] + "出发。")
        elif event in ("pump_arrival","pump_interrupted"):
            activity[t].append(prefix + who + " · " + r["text"])
            if event == "pump_interrupted" and "point" in r:
                starts.pop(r["point"])
        elif event == "pump_start":
            p = r["point"]
            assert r["location"] == PUMP and p not in starts
            starts[p] = (who, minute_of(r["time"]))
            activity[t].append(prefix + f"{who}在泵房开始核对{p}。")
        elif event == "pump_entry":
            p = r["point"]
            worker, start = starts.pop(p)
            assert who == worker and r["location"] == PUMP
            assert minute_of(r["time"])-start == r["minutes_worked"] == dispatch["work_minutes"]
            activity[t].append(prefix + r["text"])
        elif event == "pump_concern":
            concerns.append((t, who, r["action"]))
            activity[t].append(prefix + f"{who}表达了误期顾虑，选择「{r['action']}」。")
        elif r.get("source") in ("泵房巡检求援","巡检延期申请","泵房巡检回执","泵房巡检进度","器材交接回执") and event in ("resident_message","world_report"):
            if r["source"] == "泵房巡检求援":
                help_calls.append(f"{t} {r['sender']} → {r['recipient']}")
            elif r["source"] == "巡检延期申请":
                requests.append(f"{t} {r['sender']} → 市长")
            activity[t].append(prefix + f"{r['sender']} → {r['recipient']}　{r['text']}")
    assert not starts
    first = risks[0][0] if risks else None
    summary = [
        "、".join(n for t,n in risks if t == first) + " " + first if first else "无人",
        "；".join(f"{t} {n}选择「{a}」" for t,n,a in concerns) or "无人",
        "；".join(help_calls) or "无", "；".join(requests) or "无",
    ]
    return settings, {k:v for k,v in dispatch.items() if k != "seq"}, draws, activity, inbox, summary


def verify_assignment_order(rows):
    first = next(r for r in rows if r["event"] == "pump_entry")
    after = [r for r in rows if r["time"] == first["time"] and r["seq"] > first["seq"]]
    choices = [r for r in after if r["event"] == "resident_decision" and r["resident"] == first["resident"]]
    work, report = choices[:2]
    assert (work["occasion"], report["occasion"]) == ("泵房限时巡检", "签后通报巡检进度")
    start = [r for r in after if r["event"] == "pump_start" and r["decision_seq"] == work["seq"]]
    if work["action"] != "暂候":
        assert len(start) == 1 and start[0]["seq"] < report["seq"]
    deliveries = [r for r in after if r.get("source") == "泵房巡检进度"]
    for delivery in deliveries:
        assert report["seq"] == delivery["decision_seq"] < delivery["seq"]
        if start:
            assert f"{work['resident']}已经接手{start[0]['point']}" in delivery["text"]
    for view in after:
        if view["event"] != "pump_view" or view["resident"] == first["resident"] or view["location"] == PUMP:
            continue
        for delivery in deliveries:
            assert delivery["seq"] < view["seq"]
            assert (delivery["text"] in view["evidence"]) == (delivery["recipient"] == view["resident"])


def verify_kit(rows):
    assert rows[0]["kit_duty"]
    posted, = [r for r in rows if r["event"] == "kit_posted"]
    receipt, = [r for r in rows if r.get("source") == "器材交接回执" and r["recipient"] == "市长"]
    assert posted["time"].endswith("20:03") and receipt["time"].endswith("20:08")
    worker, finished = None, None
    for r in rows:
        if r["event"] == "kit_start":
            assert worker is None and finished is None and r["location"] == posted["location"]
            worker, start = r["resident"], minute_of(r["time"])
        elif r["event"] == "kit_interrupted":
            assert r["resident"] == worker
            worker = None
        elif r["event"] == "kit_signed":
            assert r["resident"] == worker and minute_of(r["time"]) - start == r["minutes_worked"] == 3
            finished, worker = r["text"], None
        elif worker and r.get("resident") == worker:
            assert r["event"] not in ("pump_depart", "pump_start", "resident_decision")
    assert worker is None and (finished or "未签") in receipt["text"]


def departure_decisions(rows):
    first = next(r for r in rows if r["event"] == "pump_entry")
    crew = next(r["recipients"] for r in rows if r["event"] == "pump_open")
    summary = {}
    for name in crew:
        if name == first["resident"]:
            continue
        actions = [r for r in rows if r.get("occasion") in ("泵房限时巡检", "第二班器材交接") and r.get("resident") == name]
        depart = next((r for r in rows if r["event"] == "pump_depart" and r["resident"] == name), None)
        cutoff = depart["seq"] if depart else rows[-1]["seq"]
        messages = [r for r in rows if r["event"] == "resident_message" and r["recipient"] == name
                    and r.get("source") in ("泵房巡检进度", "泵房巡检求援") and r["seq"] < cutoff]
        info = "；".join(f"#{r['seq']} {r['sender']}来信「{r['text']}」" for r in messages) or "只收到原巡检单"
        if rows[0].get("kit_duty"):
            views = [r for r in rows if r["event"] == "pump_view" and r["resident"] == name and r["seq"] < cutoff
                     and "你在交接台看到：" in r["evidence"]]
            if views:
                v = views[-1]
                info += "。现场所见：" + v["evidence"].split("你在交接台看到：",1)[1].rstrip("。")
                choice = next(r for r in actions if r["seq"] > v["seq"])
                info += "。可选：" + "、".join(choice["options"])
        choices = "、".join(r["action"] for r in actions if r["seq"] < cutoff) or "尚无巡检决定"
        trip = f"{depart['time'][-5:]} 从{depart['origin']}出发" if depart else "截至 20:12 未出发"
        summary[name] = f"{info}。选择「{choices}」。{trip}。"
    return summary


def trip_count(rows):
    travelers = [r["resident"] for r in rows if r["event"] == "pump_depart"]
    return f"{len(travelers)} 趟（{'、'.join(travelers) or '无人出发'}）"


def comparison(progress=False, assignment=False, kit=False):
    folder = next((f for f, selected in ((KIT,kit),(ASSIGNMENT,assignment),(PROGRESS,progress)) if selected), FOLDER)
    start = Game(None, io.StringIO())
    restore(start, SAVE)
    left, right = [column(label, order, snapshot(start), folder) for label,order in zip(LABELS,(ONE,THREE))]
    assert left[:2] == right[:2]
    assert all(left[2][key] == right[2][key] for key in left[2].keys() & right[2].keys())
    yield {FOLDER:"# 机械部限时巡检", PROGRESS:"# 巡检签字后的进度通报", ASSIGNMENT:"# 先接手巡检，再通报安排", KIT:"# 第二班的泵房巡检与器材交接"}[folder]
    yield ""
    yield ("两局使用[同一份排班前存档](../排班期限/排班前.save.json)，第二天 08:13 开始，"
           f"本机模型 {left[0][0]}，种子 2010。市长各签一次排班单，随后等到 20:12。"
           "两局的发单时间、任务、可承办人、单项工时和期限相同。")
    yield ""
    if folder in (ASSIGNMENT, KIT):
        personal = [departure_decisions(load_rows(folder / f"{label}.jsonl")) for label in LABELS]
        yield from table(("出发前收到的巡检消息与行动", *LABELS),
                         ([name, *(branch.get(name, "在场签字") for branch in personal)]
                          for name in dict.fromkeys([*personal[0], *personal[1]])))
        yield ""
    if kit:
        desks = []
        pumps = []
        for label in LABELS:
            records = load_rows(folder / f"{label}.jsonl")
            desks.append(next(r["text"] for r in records if r.get("source") == "器材交接回执"))
            pumps.append(" ".join(r["text"] for r in records if r.get("source") == "泵房巡检回执"))
        yield from table(("两地实际结果", *LABELS), [("下层泵房", *pumps), ("中层交接台", *desks)])
        yield ""
    if folder in PREVIOUS:
        yield "两局已分别与上次的对应分支核对，到第一项现场签字为止，居民的行动和世界结果逐项相同。下表只统计从巡检单发出到 20:12 的泵房行程。"
        yield ""
        trips = []
        for label in LABELS:
            old_rows = load_rows(PREVIOUS[folder] / f"{label}.jsonl")
            new_rows = load_rows(folder / f"{label}.jsonl")
            trips.append([trip_count(records) for records in (old_rows,new_rows)])
        yield from table(("从岗位出发去泵房", *LABELS), zip(("上次", "本次"), *trips))
        yield ""
    yield from table(("巡检风险与通信", *LABELS), zip(
        ("本人首见工时紧张", "记录担忧、求援或申请", "实际发出的求援私信", "实际送达市长的延期申请"), left[5], right[5]))
    for title, index, note in (
        ("居民行动与现场签字",3,"估时依据该居民当时能看到的进度。并列的同一分钟事件保留写入次序。到场和签字各自登记。"),
        ("市长收到的全部新信",4,"从排班存档开始统计。序号对应各局原始日志。"),
    ):
        yield ""
        yield "## " + title
        yield ""
        yield note
        yield ""
        a,b = left[index], right[index]
        yield from table(("游戏时间", *LABELS),
                         ([t, "\n".join(a[t]) or "—", "\n".join(b[t]) or "—"] for t in sorted(set(a)|set(b))))
    yield ""
    yield "[一班原始日志](一班.jsonl) · [三班原始日志](三班.jsonl)"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--kit", action="store_true", help="核对交接台器材单与泵房巡检的两局")
    mode.add_argument("--assignment", action="store_true", help="核对先接手再通报的两局")
    mode.add_argument("--progress", action="store_true", help="核对签字人可报进度的两局")
    print("\n".join(comparison(**vars(parser.parse_args()))))
