"""Read the sequence of events visible to one character, without loading a model."""
import argparse
from copy import deepcopy
import gzip
import json
from pathlib import Path

from bunker.simulation.world import LOCATIONS, READER, SHIRLEY

LETTERS = {"opening", "delivered", "reply", "resident_message", "world_report"}


def open_log(path):
    path = Path(path)
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8")
    return path.open(encoding="utf-8")


def read_events(stream):
    for number, line in enumerate(stream, 1):
        try:
            record = json.loads(line)
            if not isinstance(record, dict) or not {"event", "seq", "time"} <= record.keys():
                raise ValueError
        except ValueError:
            raise ValueError(f"第 {number} 行不是完整的游戏事件。") from None
        yield record


def timeline(records, observer):
    for record in records:
        kind = record["event"]
        if kind in LETTERS and observer in (record.get("sender"), record.get("recipient")):
            detail = f"{record['sender']} → {record['recipient']}　{record['text']}"
        elif kind in {"term_signature", "term_attendance", "night_attendance", "third_attendance"} and observer == record.get("resident"):
            detail = f"排班记录　{record['action']}"
        elif kind == "pump_open" and observer in record["recipients"]:
            detail = record["text"]
        elif kind == "pump_view" and observer == record["resident"]:
            detail = record["evidence"]
        elif kind in {"pump_arrival", "pump_entry", "pump_interrupted", "kit_start", "kit_signed", "kit_interrupted"} and observer == record["resident"]:
            detail = record["text"]
        elif kind in {"receipt_read", "supplement_signed"} and observer == record["resident"]:
            detail = ("亲眼翻阅副本　" if kind == "receipt_read" else "") + record["text"]
        elif kind in {"supplement_depart", "supplement_arrival", "supplement_start", "supplement_interrupted"} and observer == record["resident"]:
            detail = {"supplement_depart": "出发去交接台补办", "supplement_arrival": "抵达交接台",
                      "supplement_start": "已开始在台核对补签", "supplement_interrupted": "离台，补办核对中断"}[kind]
        elif kind == "pump_depart" and observer == record["resident"]:
            detail = f"从{record['origin']}出发去{record.get('site', '下层泵房')}。"
        elif kind == "pump_start" and observer == record["resident"]:
            detail = f"我在{record['location']}开始核对{record['point']}。"
        elif kind in {"desk_sighting", "ticket_action"} and observer == record.get("resident"):
            detail = record["text"]
        elif kind == "desk_claim" and observer == record.get("resident"):
            detail = f"签领联班单　{record['owner']} → {observer}"
        elif kind in {"desk_return", "work_entry"} and observer == record.get("resident"):
            detail = f"{record['location']}　{record['action']}"
        elif kind == "notice_removed" and observer == record.get("actor"):
            detail = f"我从{record['location']}撤下了{record['source']}。"
        elif kind == "notice_read" and observer == record.get("resident"):
            detail = f"我在{record['location']}亲眼读到：{record['text']}"
        elif kind in {"notice_copy", "notice_posted"} and observer == record.get("actor"):
            verb = "取到" if kind == "notice_copy" else "贴出"
            detail = f"我在{record['location']}{verb}：{record['text']}"
        elif kind == "resident_decision" and observer == record.get("resident"):
            detail = f"我的决定　{record['action']}"
            if record.get("priority"):
                detail += f"　当时看重　{record['priority']}"
        elif kind == "handover_entry" and observer in record.get("recipients", ()):
            detail = f"交班单　{record['text']}"
        elif kind in {"registry_entry", "work_receipt_notice"} and observer == record.get("recipient"):
            detail = record["text"]
        elif kind in {"arrived", "inspection"} and observer == record.get("resident"):
            detail = f"我到达{record['location']}。" + record.get("text", "")
        else:
            continue
        yield f"[{record['time']}] {detail}"


def attribute_trail(records, name):
    found = False
    for r in records:
        if r["event"] == "world_start" and name in r["residents"]:
            profile = r["residents"][name]
            parts = [f"精力 {profile['精力']}", f"忧虑 {profile['忧虑']}"]
            parts.extend(f"对{peer}的信任 {value}" for peer, value in profile["信任"].items())
            if profile.get("工作侧重"):
                parts.append(profile["工作侧重"])
            yield f"#{r['seq']} {r['time']}　{name}　" + "，".join(parts)
            found = True
        elif r["event"] == "attributes_changed" and r["resident"] == name:
            before, after = r["before"], r["after"]
            changes = [
                f"{field} {before[field]} → {after[field]}"
                for field in ("精力", "忧虑")
                if before[field] != after[field]
            ]
            for peer, value in after["信任"].items():
                old = before["信任"].get(peer, "此前未单列")
                if old != value:
                    changes.append(f"对{peer}的信任 {old} → {value}")
            yield f"#{r['seq']} {r['time']}　{r['reason']}　" + "，".join(changes)
            found = True
    if not found:
        yield f"这段日志没有{name}的个人属性记录。"


def decision_trace(records, number, *, full_input=False):
    decision = next((r for r in records if r["seq"] == number and r["event"] in {"resident_decision", "social_choice"}), None)
    if decision and decision["event"] == "social_choice":
        prompt = next((r for r in records if r["seq"] == decision["input_seq"] and r["event"] == "social_input"
                       and r["resident"] == decision["resident"] and r["time"] == decision["time"]), None)
        if prompt is None:
            raise ValueError("自主通信缺少对应的个人输入。")
        yield f"#{number} {decision['time']}　{decision['resident']}　{decision['status']}"
        if full_input:
            for m in prompt["messages"]:
                yield f"{m['role']}　{m['content']}"
        yield "模型原始输出　" + decision["raw"]
        if "stance" in decision and decision["status"] == "送达":
            yield "按本人可见记录寄出的正文　" + decision["text"]
        return
    if decision is None:
        raise ValueError(f"#{number} 不是居民决策。")
    actor = decision["resident"]
    yield f"#{number} {decision['time']}　{actor}　{decision['action']}"
    if "raw" not in decision:
        yield decision.get("reason", "按世界规则结算。")
        return
    inputs = [
        r
        for r in records
        if r["seq"] < number
        and r["time"] == decision["time"]
        and r["event"] == "action_input"
        and r["resident"] == actor
    ]
    if "input_seq" in decision:
        inputs = [r for r in inputs if r["seq"] == decision["input_seq"]]
        if len(inputs) != 1:
            raise ValueError(f"#{number} 的输入引用未指向该居民同时刻的行动输入。")
    if inputs:
        prompt = inputs[-1]
        if full_input:
            for message in prompt["messages"]:
                yield f'{message["role"]}　{message["content"]}'
        view = json.loads(prompt["messages"][-1]["content"])
        yield f"输入 #{prompt['seq']}　" + json.dumps(view.get("属性", {}), ensure_ascii=False)
        if "私信" in view:
            yield "收到的私信　" + view["私信"]
        yield "可选行动　" + " / ".join(decision["options"])
        if "我对来信人的看法" in view:
            yield "领班对来信人的看法　" + view["我对来信人的看法"]
    if "seed" in decision:
        yield f"本次采样种子　{decision['seed']}"
    yield "模型原始输出　" + decision["raw"]
    if decision["fallback"]:
        yield "世界使用了回退动作。"
    effects = [
        r for r in records if r.get("decision_seq") == number or number in r.get("decision_seqs", ())
    ]
    if not effects and "input_seq" not in decision:
        # Old sessions lack causal IDs. Show observed deliveries with a narrower label.
        effects = [
            r
            for r in records
            if r["seq"] > number
            and r["time"] == decision["time"]
            and r["event"] in LETTERS
            and r.get("sender") == actor
        ]
        if effects:
            yield "旧日志中该居民在同一分钟的投递"
    for e in effects:
        if e["event"] in LETTERS:
            yield f"#{e['seq']} {e['sender']} → {e['recipient']}　{e['text']}"
        elif e["event"] in {"term_signature", "term_attendance", "night_attendance", "third_attendance"}:
            yield f"#{e['seq']} {e['resident']}　{e['action']}"
        elif e["event"] in {"ticket_action", "desk_intent", "desk_claim", "desk_return", "work_entry"}:
            yield f"#{e['seq']} {e['resident']}　{e.get('location', '交接台')}　{e['action']}"
        elif e["event"] == "kit_start":
            yield f"#{e['seq']} {e['text']}"
        elif e["event"] == "pump_start":
            yield f"#{e['seq']} {actor}在{e['location']}开始核对{e['point']}。"
        elif e["event"] == "pump_depart":
            yield f"#{e['seq']} {actor}从{e['origin']}出发去{e.get('site', '下层泵房')}。"
        elif e["event"] == "pump_concern":
            yield f"#{e['seq']} {actor}担心巡检误期。"
        elif e["event"] in {"arrived", "inspection"}:
            yield f"#{e['seq']} {e['resident']}到达{e['location']}。" + e.get("text", "")
        elif e["event"] == "inquiry_deferred":
            yield f"#{e['seq']} 暂存私信，{e['retry_in_minutes']} 分钟后重看。"


def reader_trial(records):
    from bunker.tools.audit import verify
    from bunker.simulation.game import foreman_opinion

    result = verify(records)
    if result.errors or result.limits:
        raise ValueError("对照需要一份从开局起、动作和收件人核对通过的日志。")
    try:
        start = next(r for r in records if r["event"] == "start")
        profiles = deepcopy(next(r["residents"] for r in records if r["event"] == "world_start"))
        initial_trust = profiles[READER]["信任"].pop(SHIRLEY)
        decision = next(
            r
            for r in records
            if r["event"] == "resident_decision"
            and r.get("occasion") == "处理雪莉的核实来信"
            and r["resident"] == READER
        )
        before = [r for r in records if r["seq"] < decision["seq"]]
        prompt = next(
            r for r in reversed(before) if r["event"] == "action_input" and r["resident"] == READER
        )
        view = json.loads(prompt["messages"][-1]["content"])
        trust = view["属性"]["信任"].pop(SHIRLEY)
        attitude = view.pop("我对来信人的看法")
        source = next(
            r
            for r in reversed(before)
            if r["event"] == "resident_message"
            and r["sender"] == SHIRLEY
            and r["recipient"] == READER
            and r["text"] == view["私信"]
        )
    except (IndexError, KeyError, StopIteration, TypeError) as error:
        raise ValueError("日志缺少完整的开局、领班决策或雪莉的原信。") from error
    if attitude != foreman_opinion(trust):
        raise ValueError("领班对来信人的看法与这组信任值的设定不一致。")
    controls = {
        "模型及采样": [start.get(k) for k in ("model", "revision", "backend", "decision_seed")]
        + [decision.get("seed"), decision.get("temperature"), start.get("action_format", 1)],
        "居民初始状态": profiles,
        "市长命令": [(e["time"], e["command"]) for e in before if e["event"] == "command"],
        "领班的其余输入、时刻和选项": (prompt["messages"][:-1], view, decision["time"], decision["options"]),
        "原信和投递时刻": (source["text"], source["time"]),
    }
    controls["规则版本"] = start.get("rules_digest")
    return controls, initial_trust, trust, attitude, decision


def compare_reader(first, second):
    trials = [reader_trial(first), reader_trial(second)]
    for field, value in trials[0][0].items():
        if field == "规则版本" and (value is None or trials[1][0][field] is None):
            continue
        if value != trials[1][0][field]:
            raise ValueError(f"两局的{field}不相同，无法作单属性对照。")
    if trials[0][1] == trials[1][1]:
        raise ValueError("两局领班对雪莉的初始信任相同。")
    question, when = trials[0][0]["原信和投递时刻"]
    yield f"[{when}] 两局同一封原信　{SHIRLEY} → {READER}　{question}"
    for (_, initial, trust, attitude, choice), records in zip(trials, (first, second)):
        yield f"领班对雪莉信任 {initial}（决策时 {trust}）　{attitude}"
        yield f"  {choice['time']}　采样种子 {choice.get('seed','贪心')}　原始输出「{choice['raw']}」　执行「{choice['action']}」"
        if choice["fallback"]:
            yield "  这次执行使用了回退。"
        after = [r for r in records if r["seq"] > choice["seq"]]
        for target in ("市长", SHIRLEY):
            mail = [r for r in after if r["event"] in LETTERS and r["recipient"] == target]
            if mail:
                for r in mail:
                    yield f"  [{r['time']}] {r['sender']} → {target}　{r['text']}"
            else:
                yield f"  截至{records[-1]['time']}，{target}未收到新信。"


def main():
    parser = argparse.ArgumentParser(description="从一个角色的视角回看已经发生的事件。")
    parser.add_argument("file", type=Path, help="一局游戏的 JSONL 日志")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--as", dest="observer", default="市长", choices=("市长", *LOCATIONS))
    mode.add_argument("--decision", type=int, metavar="序号", help="开发者视角：查看一次决策的输入与实际动作")
    mode.add_argument("--attributes", choices=tuple(LOCATIONS), help="开发者视角：逐条核对某位居民的属性变化")
    mode.add_argument("--compare", type=Path, metavar="另一局", help="核验两局相同条件并对照领班投递")
    parser.add_argument("--full-input", action="store_true", help="和 --decision 搭配，显示当时的完整模型消息")
    args = parser.parse_args()
    if args.full_input and args.decision is None:
        parser.error("--full-input 需要指定 --decision 序号。")
    try:
        with open_log(args.file) as source:
            records = read_events(source)
            if args.compare is not None:
                with open_log(args.compare) as other:
                    for line in compare_reader(list(records), list(read_events(other))):
                        print(line)
                return
            if args.attributes is not None:
                for line in attribute_trail(records, args.attributes):
                    print(line)
                return
            lines = (
                decision_trace(list(records), args.decision, full_input=args.full_input)
                if args.decision is not None
                else timeline(records, args.observer)
            )
            for line in lines:
                print(line)
    except (ValueError, OSError) as error:
        parser.exit(2, f"无法回放：{error}\n")


if __name__ == "__main__":
    main()
