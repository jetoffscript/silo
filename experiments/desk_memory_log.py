"""核对两份续局，按时间列出林禾的亲历、实际来信、菜单和所选行动。"""
import json

from after_account_log import FOLDER as OLD, status, trial
from desk_shift_log import BRANCHES, ROOT, load_rows, table
from bunker.simulation.night_reply import local_answer
from bunker.simulation.night import DESK
from bunker.simulation.ticket_watch import CLOSE, LEAVE, RETURN

FOLDER = ROOT / "examples/空台记忆"
NAME = "林禾"


def column(label):
    base, end, _, _, _, _, meta, _ = trial(label, FOLDER)
    records = load_rows(FOLDER / (label + ".jsonl"))
    old = load_rows(OLD / (label + ".jsonl"))
    assert meta["desk_memory"] and meta["decision_seed"] == 2010
    checkpoint = lambda rows: next(r["checkpoint"] for r in rows if r["event"] == "session_restored")
    assert checkpoint(records) == checkpoint(old)
    inputs = {r["seq"]: json.loads(r["messages"][-1]["content"]) for r in records if r["event"] == "action_input"}
    actions = {r["decision_seq"]:r for r in records if "decision_seq" in r and
               r["event"] in {"ticket_action","resident_message","world_report"}}
    sighting, pending, last_views = None, [], {}
    desk = base.desk_shift
    owners = base.ticket_watch.owners(desk)
    finished = set(base.ticket_watch.finished)
    started = base.ticket_watch.in_progress(desk)
    route = []
    incoming = []
    for r in records:
        kind, t = r["event"], r["time"][-5:]
        if kind == "ticket_action" and r["action"] == CLOSE:
            finished.add(r["owner"])
        if kind in ("resident_message","delivered") and r["recipient"] == NAME:
            incoming.append((t,r["sender"],r["text"]))
            if sighting is not None:
                pending.append(r)
        if r.get("resident") != NAME:
            continue
        if kind == "desk_sighting":
            assert r["location"] == DESK and len(finished) == len(desk.posted())
            pending.clear()
            sighting = t
        if kind != "resident_decision":
            continue
        v = inputs[r["input_seq"]]
        position, opts = v["地点"], r["options"]
        if position == DESK:
            remaining = [n for n in desk.posted() if n not in finished]
            if remaining:
                facts = "亲眼看到" + "、".join(f"{n}的单仍由{owners[n]}{'核对' if n in started else '经办'}" for n in remaining)
            else:
                assert sighting == t
                facts = "亲眼看到六张单都已办结"
        elif sighting:
            assert (RETURN in opts) == bool(pending)
            assert f"{sighting}亲眼看过交接簿" in v["工作"]
            facts = f"记得 {sighting} 亲眼看见六张单都已办结。" + (
                "新收到" + "、".join(f"{m['sender']}的来信「{m['text']}」" for m in pending)
                if pending else "此后没有新的待处理来信")
            pending.clear()
        else:
            facts = "未亲眼见到清单，依据手里的排班单和先前往来"
        seq = r["seq"]
        choice = f"#{seq}「{r['raw']}」" + (f"（回退为{r['action']}）" if r["fallback"] else "")
        effect = actions.get(seq)
        if effect:
            if effect["event"] == "ticket_action":
                choice += "，" + effect["text"]
            else:
                choice += "，已送到" + effect["recipient"]
        last_views[t] = f"{position}。{facts}。可选：{'、'.join(opts)}。\n{choice}"
        if r["action"] in (LEAVE, RETURN):
            route.append((t,r["action"]))
    old_route = [(r["time"][-5:],r["action"]) for r in old if r["event"]=="ticket_action" and r["resident"]==NAME and r["action"] in (LEAVE, RETURN)]
    return last_views, route, old_route, incoming, status(end,NAME), base, meta


def comparison():
    a,b = map(column, BRANCHES)
    assert a[6]["rules_digest"] == b[6]["rules_digest"]
    yield "# 林禾在 08:15 至 08:27 的去留"
    yield ""
    yield ("从[上次两局的原始日志](../对账后续班/两局并排日志.md)核对各自的 08:15 起点。两局均用本机 Qwen2.5-1.5B、种子 2010。市长仅等候十二分钟。")
    yield ""
    yield "下表只列林禾获得决定机会的时刻。“亲眼看到”来自她在台边读到的交接簿；她离台之后，只有送给本人的新信才会再次开放回台选项。居民的模型输出只有动作原话。"
    yield ""
    yield from table(("时间", *BRANCHES), ([t, a[0].get(t,"这分钟没有新的行动决定"), b[0].get(t,"这分钟没有新的行动决定")] for t in sorted(a[0].keys() | b[0].keys())))
    def moves(route):
        return "、".join(f"{t} {label}" for t,label in route) or "无"
    yield ""
    yield from table(("记录", *BRANCHES), (
        ("08:15 手里的排班材料", *(c[5].revision.document(c[5], NAME) + local_answer(c[5], NAME) for c in (a,b))),
        ("08:15 已收到的交接台旧信", *("\n".join(f"{m['from']} → 林禾　{m['text']}" for m in col[5].ticket_watch.reminders if m["to"] == NAME) or "无" for col in (a,b))),
        ("这十二分钟实际收到的新信", *("\n".join(f"{t} {n} → 林禾　{s}" for t,n,s in col[3]) or "无" for col in (a,b))),
        ("上次实际往返", moves(a[2]), moves(b[2])),
        ("本次实际往返", moves(a[1]), moves(b[1])),
        ("08:27 岗位", a[4], b[4])))
    yield ""
    yield "[更正一班原始日志](更正一班.jsonl) · [保留三班原始日志](保留三班.jsonl)"


if __name__ == "__main__":
    print("\n".join(comparison()))
