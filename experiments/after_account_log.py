"""核对两份 08:15 续局快照，并排输出 08:27 的现场、单据与实际收信。"""
from collections import defaultdict
import io
import json

from desk_shift_log import ROOT, BRANCHES, table, load_rows
from bunker.tools.audit import minute_of, verify
from bunker.simulation.checkpoint import snapshot, restore_data
from bunker.simulation.game import Game
from bunker.simulation.night import DESK
from bunker.tools.reenact import reenact
from bunker.simulation.ticket_watch import CLOSE, HOME_START, LEAVE, RETURN
from bunker.simulation.world import ROSTER

START = ROOT / "examples/交接动作识别"
FOLDER = ROOT / "examples/对账后续班"


def status(game, name):
    location = game.world.people[name].location
    watch = game.ticket_watch
    if name in watch.home_work:
        stamp = game.clock(watch.home_work[name] - game.minutes)[-5:]
        return f"{location}，{stamp} 登记本岗工作"
    owner = watch.active_ticket(game.desk_shift, name)
    if owner and location == DESK:
        action = "核对中" if owner in watch.in_progress(game.desk_shift) else "已签领未开工"
        return f"{location}，{owner}的单{action}"
    if location == DESK:
        return "交接台，手中无未结单"
    return location + "，本轮无原岗工作登记"


def trial(label, folder=FOLDER):
    start_rows = load_rows(START / f"{label}.jsonl")
    base, _ = reenact(start_rows)
    prior_reminders = [r for r in start_rows if r.get("source") == "交接台催办"
                       and base.ticket_watch.active_ticket(base.desk_shift, r["recipient"]) == r["owner"]]
    base_clock = minute_of(base.clock())
    rows = load_rows(folder / f"{label}.jsonl")
    audit = verify(rows)
    assert not audit.errors and not audit.limits, audit.errors + audit.limits
    saved, = [r["checkpoint"] for r in rows if r["event"] == "session_restored"]
    assert saved == snapshot(base) and base.clock() == "第 3 天 08:15"
    assert not any(r["event"] in {"command","model_error"} for r in rows)
    assert sum(r["event"] == "tick" for r in rows) == 12
    metadata = ("model","revision","backend","decision_seed")
    assert rows[0]["action_format"] == (4 if rows[0].get("desk_memory") else start_rows[0]["action_format"])
    assert all(rows[0][k] == start_rows[0][k] for k in metadata)
    assert rows[0]["decision_seed"] == 2010
    game, _ = reenact(rows)
    clone = Game(None,io.StringIO())
    restore_data(clone,snapshot(game))
    assert snapshot(clone) == snapshot(game)
    assert game.clock() == "第 3 天 08:27" and game.ticket_watch.elapsed == 24
    actions, letters, mail = (defaultdict(list) for _ in range(3))
    places = {n:base.world.people[n].location for n in base.term.crew}
    homes = base.ticket_watch.home_work.copy()
    done = base.ticket_watch.finished.copy()
    inputs = {r["seq"]:r for r in rows if r["event"] == "action_input"}
    decisions, fallbacks = {}, []
    for r in rows:
        kind = r["event"]
        stamp = r["time"][-5:]
        seq = r["seq"]
        if kind == "resident_decision" and "input_seq" in r:
            name = r["resident"]
            view = json.loads(inputs[r["input_seq"]]["messages"][-1]["content"])
            assert view["地点"] == places[name]
            decisions[seq] = r
            if r["fallback"]:
                fallbacks.append(f"{stamp} #{seq} {name}「{r['raw']}」→ {r['action']}")
        elif kind == "ticket_action":
            n, action = r["resident"], r["action"]
            assert decisions[r["decision_seq"]]["action"] == action
            if action in (LEAVE, RETURN):
                places[n] = r["location"]
                homes.pop(n,None)
            else:
                assert places[n] == r["location"]
            if action == HOME_START:
                assert places[n] == ROSTER[n]["地点"]
                homes[n] = base.minutes + minute_of(r["time"]) - base_clock
            if action == CLOSE:
                assert places[n] == DESK and r["owner"] not in done
                done[r["owner"]] = n
            actions[stamp].append(f"#{seq} {n} · {r['text']}")
        elif kind == "resident_message":
            assert r["source"] == "交接台催办" and r["recipient"] != "市长"
            letters[stamp].append(f"#{seq} {r['sender']} → {r['recipient']}　{r['text']}")
        elif kind == "world_report":
            assert r["recipient"] == "市长"
            mail[stamp].append(f"#{seq} {r['sender']} → 市长　{r['text']}")
    assert done == game.ticket_watch.finished and homes == game.ticket_watch.home_work
    assert places == {n:game.world.people[n].location for n in places}
    return base, game, actions, letters, mail, fallbacks, rows[0], prior_reminders


def comparison():
    a,b = map(trial,BRANCHES)
    assert a[6]["rules_digest"] == b[6]["rules_digest"]
    yield "# 第三班 08:15 至 08:27"
    yield ""
    yield ("两局在[上次各自的 08:15 对账](../交接动作识别/两局并排日志.md)处恢复，本机 Qwen2.5-1.5B，"
           "沿用种子 2010。市长等候十二分钟。每人每轮可以做一件事，回原岗和登记本岗工作各占一次行动。")
    yield ""
    yield from table(("轮值居民", *BRANCHES),
                     ([n, *(status(c[1], n) for c in (a,b))] for n in a[0].term.crew))
    yield ""
    yield "## 交接单"
    yield ""
    yield from table(("原交单人", *BRANCHES), ([owner, *(c[0].ticket_watch.ledger(c[0].desk_shift)[owner] + " → " +
                     c[1].ticket_watch.ledger(c[1].desk_shift)[owner] for c in (a,b))] for owner in a[0].desk_shift.posted()))
    yield ""
    yield "## 08:15 前已送到未结单经办人的提醒"
    yield ""
    yield from table(BRANCHES, [tuple("\n".join(f"{r['time'][-5:]} {r['sender']} → {r['recipient']}（{r['owner']}的单）"
                         for r in c[7]) or "08:15 已清单" for c in (a,b))])
    for index, title in ((2,"实际移动、开工与签字"),(3,"这十二分钟新送达的居民私信"),(4,"市长新收到的原信")):
        yield ""
        yield "## " + title
        yield ""
        times = sorted(a[index].keys() | b[index].keys())
        yield from table(("时间", *BRANCHES), ([t, *("\n".join(c[index].get(t,[])) or "—" for c in (a,b))] for t in times))
        if not times:
            yield "| 08:15–08:27 | 无 | 无 |"
    if a[5] or b[5]:
        yield ""
        yield "## 未匹配到可执行动作的原答"
        yield ""
        yield from table(BRANCHES, [("\n".join(a[5]) or "无","\n".join(b[5]) or "无")])
    yield ""
    yield "[更正一班续局原始日志](更正一班.jsonl) · [保留三班续局原始日志](保留三班.jsonl)"


if __name__ == "__main__":
    print("\n".join(comparison()))
