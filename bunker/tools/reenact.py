"""Re-execute recorded commands against the rules, using exact recorded model inputs/outputs."""
import argparse
from collections import defaultdict, deque
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bunker.simulation.checkpoint import restore_data, save
from bunker.simulation.game import Game
from bunker.tools.replay import open_log, read_events
from bunker.simulation.world import CORE, LOCATIONS

# Compare player-visible deliveries, world outcomes and actual choices. Diagnostic record
# numbers can change when a menu is skipped or a new instrumentation event is added.
OUTCOMES = {
    "plan_created", "plan_review",
    "supplement_depart", "supplement_arrival", "receipt_read", "supplement_start", "supplement_signed", "supplement_interrupted",
    "social_choice", "kit_posted", "kit_start", "kit_signed", "kit_interrupted",
    "pump_open", "pump_view", "pump_concern", "pump_depart", "pump_arrival", "pump_start", "pump_entry",
    "pump_interrupted", "pump_ruling",
    "trial_desk_request", "trial_private_letter", "desk_sighting", "ticket_action", "desk_intent", "desk_claim", "desk_return", "work_entry",
    "revision_registered", "third_attendance", "night_plan", "term_issued", "term_signature", "term_attendance", "night_attendance",
    "delivered",
    "reply",
    "resident_message",
    "world_report",
    "permission",
    "notice_copy",
    "notice_posted",
    "notice_read",
    "notice_removed",
    "removal_order",
    "attributes_changed",
    "resident_decision",
    "dispatch_closed",
    "council_closed",
    "petition_opened",
    "petition_closed",
    "pilot_closed",
    "handover_closed",
    "arrived",
    "inspection",
    "report_order",
    "work_receipt_notice",
    "dispatch_order",
    "handover_circulated",
}
IGNORED = {"seq", "input_seq", "decision_seq", "decision_seqs", "normalized", "fallback_action"}


class RecordedModel:
    def __init__(self, records):
        self.calls = deque()
        self.used = 0
        self.divergence = None
        pending = {}
        for record in records:
            kind = record["event"]
            who = record.get("resident") or record.get("sender")
            if kind in {"model_input", "action_input", "social_input"}:
                call = {
                    "seq": record["seq"],
                    "messages": record["messages"],
                    "output": None,
                    "error": None,
                    "seed": None,
                }
                self.calls.append(call)
                pending[who] = call
            elif kind == "model_error" and who in pending:
                pending[who]["error"] = record["detail"]
            elif kind == "reply" and who in pending:
                pending.pop(who)["output"] = record["text"]
            elif kind in {"resident_decision", "social_choice"} and "raw" in record and who in pending:
                call = pending.pop(who)
                call["output"], call["seed"] = record["raw"], record.get("seed")

    def fail(self, detail):
        self.divergence = detail
        raise ValueError(detail)

    def read(self, messages, seed):
        if not self.calls:
            self.fail("出现日志里没有的模型请求。")
        call = self.calls.popleft()
        if messages != call["messages"] or seed != call["seed"]:
            self.fail(f"#{call['seq']} 模型的实际输入或采样种子发生变化。")
        self.used += 1
        if call["error"] is not None:
            raise RuntimeError(call["error"])
        if call["output"] is None:
            self.fail(f"#{call['seq']} 日志中缺少推理结果。")
        return call["output"]

    def __call__(self, messages):
        return self.read(messages, None)

    def sample_action(self, messages, seed):
        return self.read(messages, seed)


def outcomes(records):
    return [{k: v for k, v in r.items() if k not in IGNORED} for r in records if r["event"] in OUTCOMES]


def verify_causes(expected, actual):
    # A terminal can generate extra menu records. Match the substantive events
    # before comparing their local sequence IDs, which may differ across logs.
    def key(event):
        return json.dumps(
            {k: v for k, v in event.items() if k not in IGNORED}, sort_keys=True, ensure_ascii=False
        )

    by_event = defaultdict(deque)
    for event in actual:
        by_event[key(event)].append(event)
    matched = {}
    for event in expected:
        candidates = by_event.get(key(event))
        if candidates:
            matched[event["seq"]] = candidates.popleft()
    for event in expected:
        if "normalized" in event and event["normalized"] != matched.get(event["seq"], {}).get("normalized"):
            raise ValueError(f"#{event['seq']} 的规范化输出与原始文本不符。")
        if "fallback_action" in event and event["fallback_action"] != matched.get(event["seq"], {}).get(
            "fallback_action"
        ):
            raise ValueError(f"#{event['seq']} 记录的回退动作与当前规则不符。")
        for field in ("input_seq", "decision_seq", "decision_seqs"):
            if field not in event:
                continue
            refs = event[field] if field == "decision_seqs" else [event[field]]
            current = matched.get(event["seq"], {})
            targets = [matched.get(ref, {}).get("seq") for ref in refs]
            wanted = targets if field == "decision_seqs" else targets[0]
            if any(ref is None for ref in targets) or field not in current or current[field] != wanted:
                raise ValueError(f"#{event['seq']} 的因果引用与真实执行链不符。")


def deliver_trial_letter(game, sender, recipient, text):
    """Record the controlled input separately from the actual resident-to-resident delivery."""
    if sender == recipient or sender not in game.world.people or recipient not in game.world.people:
        raise ValueError("对照私信需要两位不同的在场居民。")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("对照私信缺少正文。")
    game.emit("trial_private_letter", sender=sender, recipient=recipient, text=text)
    game.world.private_message(sender, recipient, text, "对照试验来信")


def reenact(records, until_minute=None, *, legacy_profile=None):
    resumed = next((e for e in records if e["event"] == "session_restored"), None)
    if resumed is not None and "checkpoint" not in resumed:
        raise ValueError("这段旧续局日志缺少起点快照。可按角色回放，或从原始开局重演。")
    initial = next((e for e in records if e["event"] == "world_start"), None)
    if not initial and legacy_profile is None:
        raise ValueError("缺少开局居民属性。若知道原始配置，可用 --legacy-profile 明确指定。")
    start = next((e for e in records if e["event"] == "start"), {})
    model = RecordedModel(records)
    log = io.StringIO()
    with TemporaryDirectory() as folder:
        profile = legacy_profile
        if initial:
            profile = Path(folder) / "profile.json"
            profile.write_text(json.dumps(initial["residents"], ensure_ascii=False))
        prior_format = 1 if any("normalized" in e for e in records) else 0
        game = Game(
            model,
            log,
            profile,
            historical=set(initial["residents"]) <= set(CORE) if initial else True,
            decision_seed=start.get("decision_seed"),
            action_format=start.get("action_format", prior_format),
            night_rules=start.get("night_rules", 1),
            duty_followup=start.get("duty_followup", False),
            desk_memory=start.get("desk_memory", False),
            pump_enabled=start.get("pump_enabled", False),
            pump_progress=start.get("pump_progress", False),
            pump_assignment=start.get("pump_assignment", False),
            kit_duty=start.get("kit_duty", False),
            free_contact=start.get("free_contact", False),
            work_accounts=start.get("work_accounts", False),
            reply_timing=start.get("reply_timing", False),
            departure_timing=start.get("departure_timing", False),
            decision_priorities=start.get("decision_priorities", False),
            threaded_replies=start.get("threaded_replies", False),
            plan_addresses=start.get("plan_addresses",False),
            personal_plans=start.get("personal_plans",False),
            receipt_followup=start.get("receipt_followup",False), receipt_copy=start.get("receipt_copy",False),
            duty_site=start.get("duty_site", "机械部"),
        )
    if initial:
        for name, person in initial["residents"].items():
            game.world.people[name].location = person["location"]
    if resumed is not None:
        restore_data(game, resumed["checkpoint"])
        if until_minute is not None and until_minute < game.minutes:
            raise ValueError("所选时刻早于这段续局的起点。")
    skip_tick = False
    boundary = len(records)
    for i, record in enumerate(records):
        kind = record["event"]
        if kind == "trial_desk_request" and until_minute is not None and game.minutes >= until_minute:
            boundary = i
            break
        if kind == "trial_private_letter":
            if record["time"] != game.clock() or skip_tick:
                raise ValueError("对照私信的时刻与重演时钟不符。")
            deliver_trial_letter(game, record["sender"], record["recipient"], record["text"])
            continue
        if kind == "reports_displayed":
            if len(game.reports) != record["count"]:
                raise ValueError("市长待阅来信数量与实际展示不符。")
            game.reports.clear()
            continue
        if kind not in {"command", "tick"}:
            continue
        if skip_tick:
            if kind != "tick" or record["time"] != game.clock():
                raise ValueError("市长命令缺少正确的时钟推进记录。")
            skip_tick = False
            continue
        if until_minute is not None and game.minutes >= until_minute:
            boundary = i
            break
        if kind == "command":
            if record["time"] != game.clock():
                raise ValueError("命令时间与重演时钟不一致。")
            if record["command"] == "下一天" and until_minute is not None:
                from bunker.simulation.dispatch import MORNING

                if game.minutes < until_minute < MORNING:
                    raise ValueError("所选时刻位于轮休跳过的时间段。")
            game.turn(record["command"])
            skip_tick = True
        else:
            request = records[i-1] if i else {}
            if request.get("event") == "trial_desk_request":
                from bunker.simulation.trial_mail import wait_with_desk_request
                if request["time"] != game.clock():
                    raise ValueError("对照请求的登记时间与存档不符。")
                wait_with_desk_request(game, request["sender"], request["recipient"], request["point"], request["text"],
                                       priorities_on_delivery=request.get("priorities_on_delivery", False))
            else:
                game.wait()
            if record["time"] != game.clock():
                raise ValueError("等候时间与重演时钟不一致。")
        if model.divergence is not None:
            raise ValueError(model.divergence)
    if skip_tick:
        raise ValueError("日志在命令的时钟推进记录之前结束。")
    actual_records = list(read_events(io.StringIO(log.getvalue())))
    observed = outcomes(actual_records)
    expected = outcomes(records[:boundary])
    if until_minute is not None and game.minutes < until_minute:
        raise ValueError("所选时刻晚于这份日志的终点。")
    if observed != expected:
        mismatch = next(
            (i for i, (a, b) in enumerate(zip(observed, expected)) if a != b),
            min(len(observed), len(expected)),
        )
        raise ValueError(f"第 {mismatch+1} 个动作或世界结果与原日志不符。请使用生成它的代码版本。")
    verify_causes(records[:boundary], actual_records)
    if until_minute is None and model.calls:
        raise ValueError("重演结束后仍有未消费的模型请求。")
    return game, {"model_calls": model.used, "outcomes": len(observed)}


def resident_memory(game, name):
    yield f"{name}的市长通信"
    for mail in game.history[name]:
        if mail["role"] == "user":
            yield f"市长 → {name}　{mail['content']}"
        elif mail["role"] == "assistant":
            yield f"{name} → 市长　{mail['content']}"
    yield f"{name}的个人经历"
    yield from game.world.people[name].observations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--minute", type=int, help="从第一天 13:05 起经过的分钟，重演至该分钟")
    parser.add_argument("--legacy-profile", type=Path, help="为未记录开局属性的早期日志提供已知的居民配置")
    parser.add_argument("--memory", choices=tuple(LOCATIONS), help="列出这一刻该居民已保存的个人通信和经历")
    parser.add_argument("--save", type=Path, help="保存已验证的分支起点")
    args = parser.parse_args()
    if args.minute is not None and args.minute < 0:
        parser.error("分钟必须为非负数")
    try:
        with open_log(args.file) as source:
            records = list(read_events(source))
        game, counts = reenact(records, args.minute, legacy_profile=args.legacy_profile)
        if args.legacy_profile and not any(e["event"] == "world_start" for e in records):
            print(f"原日志未记录开局属性。本次重演使用 {args.legacy_profile}。")
        print(f"{game.clock()}　验证了 {counts['model_calls']} 次推理记录、{counts['outcomes']} 个动作和结果。")
        if args.memory:
            for line in resident_memory(game, args.memory):
                print(line)
        if args.save:
            if args.save.exists():
                raise ValueError("目标存档已存在，请选用新的文件名。")
            save(game, args.save)
            print(args.save.resolve())
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(2, f"无法重演：{error}\n")


if __name__ == "__main__":
    main()
