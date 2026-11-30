"""把旧原话在旧情境中的识别结果，与新实跑同一时刻的世界动作分开核对。"""
from collections import defaultdict
import io

from ticket_watch_log import BRANCHES, OLD, OPEN, ROOT, column, load_rows, table
from bunker.simulation.checkpoint import restore, snapshot
from bunker.simulation.game import Game
from bunker.agents.inference import action_text
from bunker.simulation.revision import AMEND, RETAIN
from bunker.simulation.ticket_watch import CLOSE, WAIT, ticket_action

PREVIOUS = ROOT / "examples/交接单跟进"
FOLDER = ROOT / "examples/交接动作识别"


def followups(rows):
    holders = {}
    for r in rows:
        event = r["event"]
        if event == "desk_claim":
            holders[r["resident"]] = r["owner"]
        elif event == "ticket_action":
            who, label = r["resident"], r["action"]
            if label.startswith("接") and label.endswith("的单"):
                assert who not in holders
                holders[who] = r["owner"]
            elif label == CLOSE:
                assert holders.pop(who) == r["owner"]
        elif event == "resident_decision" and r.get("occasion") == "交接单跟进":
            active = holders.get(r["resident"])
            if "active_ticket" in r:
                assert active == r["active_ticket"]
            yield (r["time"][-5:], r["resident"]), (r, active)


def actual_text(r, effects):
    effect = effects.get(r["seq"])
    if effect is None:
        assert r["action"] == WAIT
        return WAIT + ("（回退）" if r["fallback"] else "（主动选择）")
    if effect["event"] == "ticket_action":
        return effect["text"].removeprefix("我")
    return r["action"] + "，已送达" + effect["recipient"]


def trial(label, cmd, base):
    before = load_rows(PREVIOUS / f"{label}.jsonl")
    after = load_rows(FOLDER / f"{label}.jsonl")
    old = column(label, cmd, base, PREVIOUS)
    new = column(label, cmd, base, FOLDER)
    assert old[5][:4] == new[5][:4] and old[5][-1] == 2 and new[5][-1] == 3
    assert all(old[4][k] == new[4][k] for k in old[4].keys() & new[4].keys())
    decisions = dict(followups(after))
    effects = {r["decision_seq"]:r for r in after if r["event"] in {"ticket_action","resident_message","world_report"}
               and r["time"] > OPEN and "decision_seq" in r}
    original, recognized, fallback = {}, [], []
    for key, (prev, active) in followups(before):
        if not prev["fallback"]:
            continue
        raw = prev["raw"]
        normalized = ticket_action(action_text(raw), prev["options"], active)
        accepted = normalized in prev["options"]
        reinterpretation = normalized + (f"（{active}的单）" if active else "") if accepted else "保持回退"
        old_line = f"旧 #{prev['seq']}「{raw}」→ {reinterpretation}"
        if key in decisions:
            curr = decisions[key][0]
            new_line = f"实跑 #{curr['seq']}「{curr['raw']}」→ " + actual_text(curr, effects)
        else:
            new_line = "这一次没有该行动机会"
        original[key] = old_line + "\n" + new_line
    for (t,n),(r,active) in decisions.items():
        raw = action_text(r["raw"])
        if r["fallback"] or raw != r["normalized"]:
            line = f"{t} #{r['seq']} {n}「{r['raw']}」→ " + actual_text(r,effects)
            (fallback if r["fallback"] else recognized).append(line)
    mail = defaultdict(list)
    for r in after:
        if r["event"] == "world_report" and r["recipient"] == "市长":
            mail[r["time"]].append(f"#{r['seq']} {r['sender']} → 市长　{r['text']}")
    return old, new, original, recognized, fallback, mail


def comparison():
    initial = Game(None,io.StringIO())
    restore(initial, OLD / "收到改签询问.save.json")
    a,b = (trial(label,cmd,snapshot(initial)) for label,cmd in zip(BRANCHES,(AMEND,RETAIN)))
    assert a[1][5] == b[1][5] and a[1][5][3] == 2010
    assert all(a[1][4][k] == b[1][4][k] for k in a[1][4].keys() & b[1][4].keys())
    yield "# 第三班交接动作识别"
    yield ""
    yield ("同一份[改签询问存档](../正式改签/收到改签询问.save.json)，第二天 20:16。两局均使用本机 Qwen2.5-1.5B 和种子 2010。"
           "下达改签或保留三班后，市长只等候。两局各自复现了上次 08:03 的现场。")
    yield ""
    yield "## 上次回退的原话与本次实际动作"
    yield ""
    yield "“旧”列出上次的原答，用新规则在当时的持单状态和可选动作中重新判读。“实跑”列出这次同一位居民同一分钟的真实原答和落地动作。序号可在对应版本的原始日志定位。"
    yield ""
    yield from table(("时间 · 居民", *BRANCHES),
                     ([f"{t} {n}", a[2].get((t,n),"—"), b[2].get((t,n),"—")] for t,n in sorted(a[2].keys() | b[2].keys())))
    yield ""
    yield "## 08:15 逐单对账"
    yield ""
    yield from table(("原交单人", *BRANCHES), ([owner, *("上次 " + c[0][0][owner][-1][6:] + "\n本次 " + c[1][0][owner][-1][6:] for c in (a,b))]
                     for owner in a[1][0]))
    yield ""
    yield "## 市长收到的原信"
    yield ""
    yield from table(("送达时间", *BRANCHES), ([t, "\n".join(a[5].get(t,[])) or "—", "\n".join(b[5].get(t,[])) or "—"]
                     for t in sorted(a[5].keys() | b[5].keys())))
    yield ""
    yield "## 本次识别与回退"
    yield ""
    for index, title in ((3,"原话换成了可执行动作"), (4,"仍退回稍后再看")):
        yield title
        yield ""
        yield from table(BRANCHES, [("\n".join(a[index]) or "无", "\n".join(b[index]) or "无")])
        yield ""
    yield "[上次逐单记录](../交接单跟进/两局并排日志.md) · [本次更正一班原始日志](更正一班.jsonl) · [本次保留三班原始日志](保留三班.jsonl)"


if __name__ == "__main__":
    print("\n".join(comparison()))
