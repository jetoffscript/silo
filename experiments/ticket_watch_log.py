"""从两份真实游戏日志重演第三班的逐单进度、私信、市长收件。"""
from collections import defaultdict
import io
import json

from desk_shift_log import BRANCHES, OLD, ROOT, load_rows, table
from bunker.simulation.desk_shift import HOME
from bunker.tools.audit import verify
from bunker.simulation.checkpoint import restore, restore_data, snapshot
from bunker.simulation.game import Game
from bunker.tools.reenact import outcomes, reenact
from bunker.simulation.revision import AMEND, RETAIN
from bunker.simulation.ticket_watch import BEGIN, CLOSE, RETURN, LEAVE

FOLDER = ROOT / "examples/交接单跟进"
PREVIOUS = ROOT / "examples/交接开工"
OPEN = "第 3 天 08:03"


def column(label, cmd, base, folder=None):
    rows = load_rows((FOLDER if folder is None else folder) / f"{label}.jsonl")
    audit = verify(rows)
    assert not audit.errors and not audit.limits, (audit.errors, audit.limits)
    assert not any(r["event"] == "model_error" for r in rows)
    restored, = [r for r in rows if r["event"] == "session_restored"]
    assert restored["checkpoint"] == base
    assert [r["command"] for r in rows if r["event"] == "command"] == [cmd]
    assert outcomes(load_rows(PREVIOUS / f"{label}.jsonl")) == outcomes([r for r in rows if r["time"] <= OPEN])
    game, _ = reenact(rows)
    again = Game(None, io.StringIO())
    restore_data(again, snapshot(game))
    assert snapshot(again) == snapshot(game)
    assert game.clock() == "第 3 天 08:15" and game.ticket_watch.elapsed == 12
    desk, watch = game.desk_shift, game.ticket_watch
    tickets = {o: [("08:03 " + desk.claims[o] + "已领" if o in desk.claims else "08:03 待领")] for o in desk.posted()}
    claims = desk.claims.copy()
    started = {o:n for n,o in desk.working.items() if o != HOME}
    finished = {}
    mail, social, infra = defaultdict(list), defaultdict(list), defaultdict(list)
    seeds, fallbacks = {}, []
    delivered = defaultdict(list)
    inputs = {r["seq"]: r for r in rows if r["event"] == "action_input"}
    followup = [r for r in rows if r["event"] == "resident_decision" and r.get("occasion") == "交接单跟进"]
    for r in rows:
        if r["time"] <= OPEN:
            continue
        stamp = r["time"][-5:]
        kind, seq = r["event"], r["seq"]
        tag = f"{stamp} #{seq} "
        if kind == "resident_decision" and r.get("occasion") == "交接单跟进":
            seeds[stamp, r["resident"]] = r["seed"]
            view = json.loads(inputs[r["input_seq"]]["messages"][-1]["content"])
            for letter in delivered[r["resident"]][-3:]:
                assert f"{letter['sender']}此前来信：{letter['text']}" in view["工作"]
            if view["地点"] != "中层联班交接台":
                assert "亲眼看到的交接簿" not in view["工作"]
            if r["fallback"]:
                fallbacks.append(tag + f"{r['resident']}原答「{r['raw']}」，执行「{r['action']}」")
        if kind == "resident_message":
            delivered[r["recipient"]].append(r)
            response = next((d for d in followup if d["resident"] == r["recipient"] and d["seq"] > seq), None)
            next_action = (f"下次行动 {response['time'][-5:]} #{response['seq']} {response['action']}" if response
                           else "截至对账未再行动")
            social[stamp].append(f"#{seq} {r['sender']} → {r['recipient']}　{r['text']}（{next_action}）")
        if kind == "world_report":
            mail[stamp].append(f"#{seq} {r['sender']} → 市长　{r['text']}")
        if kind != "ticket_action":
            continue
        n, a, o = r["resident"], r["action"], r["owner"]
        if a in (RETURN, LEAVE):
            prior = "此前收到过催办信" if delivered[n] else "此前未收到催办信"
            infra[stamp].append(f"#{seq} {n} · {a}（{r['location']}，{prior}）")
            continue
        if a == BEGIN:
            assert claims[o] == n and o not in started
            started[o] = n
        elif a == CLOSE:
            assert started[o] == n and o not in finished
            finished[o] = n
        else:
            assert o not in claims
            claims[o] = n
        tickets[o].append(tag + n + " · " + a)
    assert (claims, started, finished) == (watch.owners(desk), watch.in_progress(desk), watch.finished)
    for o,state in watch.ledger(desk).items():
        tickets[o].append("08:15 " + state)
    settings = tuple(rows[0][k] for k in ("model","backend","revision","decision_seed","rules_digest","action_format"))
    return tickets, social, infra, mail, seeds, settings, fallbacks


def comparison():
    initial = Game(None, io.StringIO())
    restore(initial, OLD / "收到改签询问.save.json")
    a,b = (column(label,cmd,snapshot(initial)) for label,cmd in zip(BRANCHES,(AMEND,RETAIN)))
    assert a[5] == b[5] and a[5][3] == 2010
    assert all(a[4][k] == b[4][k] for k in a[4].keys() & b[4].keys())
    yield "# 第三班六张交接单"
    yield ""
    yield ("从[第二天 20:16 的改签询问存档](../正式改签/收到改签询问.save.json)分别签发一班更正单、保留原三班，之后市长只等候。"
           "两局前段分别复现了[上次截至 08:03 的逐人日志和全部来信](../交接开工/两局并排日志.md)。"
           f"均用 {a[5][0]} 在本机推理，行动种子 2010。")
    yield ""
    yield from table(("原交单人", *BRANCHES), ([o, "\n".join(a[0][o]), "\n".join(b[0][o])] for o in a[0]))
    for i,heading in ((1,"实际送达的居民私信"), (2,"实际返回交接台或离台"), (3,"08:03 后送到市长办公室的原信")):
        yield ""
        yield "## " + heading
        yield ""
        times = sorted(a[i].keys() | b[i].keys())
        yield from table(("时间", *BRANCHES), ([t, "\n".join(a[i].get(t, [])) or "—", "\n".join(b[i].get(t, [])) or "—"] for t in times))
        if not times:
            yield "| 08:04–08:15 | 无 | 无 |"
    yield ""
    yield f"本段分别取得 {len(a[4])} 和 {len(b[4])} 次居民决定。无效输出回退为稍后再看的次数分别为 {len(a[6])}、{len(b[6])}。"
    if a[6] or b[6]:
        yield ""
        yield from table(BRANCHES, [("\n".join(a[6]) or "无", "\n".join(b[6]) or "无")])
    yield ""
    yield "[更正一班原始日志](更正一班.jsonl) · [保留三班原始日志](保留三班.jsonl)"


if __name__ == "__main__":
    print("\n".join(comparison()))
