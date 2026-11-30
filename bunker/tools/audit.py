"""核对事件日志的动作来源、投递及公开材料，不调用模型。"""
import argparse
from dataclasses import dataclass, field
import json
import re
from pathlib import Path


from bunker.paths import ROOT
from bunker.simulation.ticket_watch import BEGIN, CLOSE, ticket_action
from bunker.simulation.desk_shift import handover_action
from bunker.simulation.night import attendance_action
from bunker.agents.inference import ACTION_FORMAT, action_text, split_priority
from bunker.simulation.council import PILOT
from bunker.simulation.dispatch import DEPARTMENT
from bunker.tools.replay import open_log, read_events
from bunker.simulation.world import ARCHIVIST, LOCATIONS, READER, SHIRLEY, WORKER
from bunker.simulation.petition import (
    AGREED,
    DECLINED,
    EMPTY_RECORD,
    FORM as JOINT_FORM,
    INQUIRY as JOINT_INQUIRY,
    inquiry_delivered,
)


@dataclass
class Audit:
    events: int = 0
    choices: int = 0
    fallbacks: int = 0
    errors: list = field(default_factory=list)
    limits: list = field(default_factory=list)


@dataclass
class CouncilAudit:
    votes: dict = field(default_factory=dict)
    petitioner: str = ""
    delivered: set = field(default_factory=set)
    replies: dict = field(default_factory=dict)
    vote_seqs: list = field(default_factory=list)
    reply_seqs: list = field(default_factory=list)

    def observe(self, record, check):
        kind = record["event"]
        if kind == "session_restored" and record.get("checkpoint"):
            saved = record["checkpoint"]
            council = saved.get("council", {})
            self.votes.update(council.get("votes", {}))
            if council.get("proposal") == "待联署":
                self.petitioner = council["petitioner"]
                text = f"{self.petitioner}给我的私信：{DEPARTMENT[self.petitioner]}提议：{PILOT}"
                self.delivered.update(n for n in DEPARTMENT if text in saved["people"][n]["observations"])
        elif kind == "resident_decision":
            who, action = record["resident"], record["action"]
            occasion = record.get("occasion")
            if occasion == "三层议事":
                check(who in DEPARTMENT and who not in self.votes, "无资格者或重复表态")
                self.votes[who] = action
                self.vote_seqs.append(record["seq"])
            elif occasion == "起草联班修订案":
                check(self.votes.get(who) == "要求协调", "受理人没有在议事时提出协调申请")
                if action == "提出一班试行":
                    self.petitioner = who
            elif occasion == "审阅同事的修订案":
                check(who in self.delivered and who not in self.replies, "联署前缺少该代表收到修订案的记录，或重复表态")
                self.replies[who] = action
                self.reply_seqs.append(record["seq"])
        elif kind == "resident_message" and record.get("source") == "联班修订案":
            peer = record["recipient"]
            check(
                record["sender"] == self.petitioner and peer in DEPARTMENT and peer != self.petitioner,
                "修订案的提议人与实际收件人不符",
            )
            self.delivered.add(peer)
        elif kind == "world_report" and "decision_seqs" in record:
            reference = {"具名议事纪要": self.vote_seqs, "试行班签署记录": self.reply_seqs}
            if record.get("source") in reference:
                check(record["decision_seqs"] == reference[record["source"]], "具名回执引用的代表决策不完整或与实际表态不符")
        elif kind == "council_closed":
            check(set(self.votes) == set(DEPARTMENT) and record["votes"] == self.votes, "议事纪要与实际表态不符")
        elif kind == "pilot_closed":
            expected = {self.petitioner} | {n for n, a in self.replies.items() if a == "同意试行"}
            check(set(self.replies) == set(DEPARTMENT) - {self.petitioner}, "试行班封单缺少代表答复")
            check(
                set(record["signers"]) == expected
                and len(expected) == len(record["signers"])
                and record["petitioner"] == self.petitioner,
                "试行班签署记录与实际提案、表态不符",
            )


def minute_of(time):
    m = re.fullmatch(r"第 (\d+) 天 ([0-2]\d):([0-5]\d)", time)
    if not m or int(m[1]) < 1 or int(m[2]) >= 24:
        raise ValueError("联名收件时间格式无效")
    return (int(m[1]) - 1) * 1440 + int(m[2]) * 60 + int(m[3])


@dataclass
class PetitionAudit:
    deadline: int = -1
    invited: bool = False
    received: bool = False
    signed: bool = False
    replied: bool = False
    filed: bool = False
    awaiting_empty: bool = False

    def observe(self, record, check, votes):
        kind = record["event"]
        source = record.get("source")
        if kind == "session_restored" and record.get("checkpoint"):
            saved = record["checkpoint"]
            petition = saved.get("petition", {})
            if petition.get("due") is not None:
                self.deadline = minute_of(record["time"]) + petition["due"] - saved["minutes"]
            if petition.get("asked"):
                notes = saved["people"]
                self.received = inquiry_delivered(
                    notes[SHIRLEY]["observations"], notes[WORKER]["observations"]
                )
                check(self.received, "存档中的联名征询缺少私下寄信和收信记录")
        elif kind == "petition_opened":
            check(votes.get(SHIRLEY) == "要求协调" and record["actor"] == "市长", "联名收件缺少公开申请或市长授权")
            self.deadline = minute_of(record["time"]) + 2
            check(minute_of(record["deadline"]) == self.deadline, "联名收件截止时间不符")
        elif record.get("occasion") == "是否征询同事联名":
            check(
                record["resident"] == SHIRLEY and minute_of(record["time"]) + 1 == self.deadline,
                "联名征询时机或居民不符",
            )
            self.invited = record["action"] == "私下征询农场"
        elif source == "联名征询" and kind == "resident_message":
            self.received = (
                self.invited
                and record["sender"] == SHIRLEY
                and record["recipient"] == WORKER
                and record["text"] == JOINT_INQUIRY
            )
            check(self.received, "联名征询的发件人、收件人或原话不符")
        elif record.get("occasion") == "回复同事的联名征询":
            check(
                self.received
                and record["resident"] == WORKER
                and minute_of(record["time"]) == self.deadline,
                "签署人未收到征询，或答复时机不符",
            )
            self.signed = record["action"] == "签署联名意见"
        elif source == "联名回执":
            self.replied = (
                self.received
                and kind == "resident_message"
                and record["sender"] == WORKER
                and record["recipient"] == SHIRLEY
                and record["text"] == (AGREED if self.signed else DECLINED)
                and minute_of(record["time"]) == self.deadline
            )
            check(self.replied, "给雪莉的私信回执收件人、时间或正文不符")
        elif source == "两层联名意见书" and kind == "world_report":
            self.filed = (
                self.replied
                and self.signed
                and record["sender"] == WORKER
                and record["recipient"] == "市长"
                and record["text"] == JOINT_FORM
            )
            check(self.filed, "市长收到的联名意见书缺少两人的实际同意")
        elif kind == "petition_closed":
            check(
                record["filed"] == self.filed
                and self.received == self.replied
                and minute_of(record["time"]) == self.deadline,
                "联名窗口结单与实际回执、时刻或投递不符",
            )
            self.awaiting_empty = not self.filed
        elif source == "联名窗口登记簿":
            check(
                self.awaiting_empty
                and kind == "world_report"
                and record["sender"] == ARCHIVIST
                and record["recipient"] == "市长"
                and record["text"] == EMPTY_RECORD
                and minute_of(record["time"]) == self.deadline,
                "空件登记的发件人、收件人、时刻或正文不符",
            )
            self.awaiting_empty = False


def verify(records):
    result = Audit()
    plan_addresses = False
    action_format = ACTION_FORMAT
    letters = {}
    inputs = {}
    active_tickets = {}
    drafts = {}
    awaiting_delivery = {}
    receipt_tasks = {}
    planned_sends = {}
    trial_request = None
    desk_posted = None
    forwarded = None
    decisions = {}
    received = set()
    permitted = copied = posted = restored = False
    council = CouncilAudit()
    petition = PetitionAudit()
    removal_order = False
    for expected, e in enumerate(records, 1):
        result.events += 1
        seq, kind = e["seq"], e["event"]

        def check(ok, message, *, earlier=False):
            if not ok:
                target = result.limits if earlier and restored else result.errors
                target.append(f"#{seq} {message}")

        check(seq == expected, f"事件序号应为 {expected}")
        council.observe(e, check)
        petition.observe(e, check, council.votes)
        if "decision_seqs" in e:
            causes = e["decision_seqs"]
            check(
                isinstance(causes, list)
                and len(causes) == len(set(causes))
                and all(i in decisions for i in causes),
                "公共回执的决策序号缺失或重复",
            )
        if "decision_seq" in e:
            cause = decisions.get(e["decision_seq"])
            check(cause is not None and e["decision_seq"] < seq, "动作引用的决策序号不存在")
            if cause:
                check(cause["time"] == e["time"], "直接投递引用了别的时刻的决策")
                if e.get("source") == "协调席回执":
                    check(
                        cause.get("occasion") == "起草联班修订案" and cause["resident"] == e["sender"],
                        "协调席回执与提议人的选择不符",
                    )
        if kind == "resident_message" and "letter_id" in e:
            letters[e["letter_id"]] = (e["sender"], e["recipient"])
        if kind == "social_input":
            drafts[seq] = e
        elif kind == "social_choice":
            prompt = drafts.pop(e["input_seq"], {})
            check((prompt.get("time"), prompt.get("resident"), prompt.get("reply_to")) ==
                  (e["time"], e["resident"], e["reply_to"]), "正文与收件选择缺少同一份输入")
            if "stance" in e:
                from bunker.simulation.work_account import reply_stances, receipt_reply
                view = json.loads(prompt["messages"][-1]["content"])
                q = view["本信请求"]
                stance = action_text(e["raw"])
                check(q["被请求人"] == e["resident"] and q["发件人"] == prompt["recipient"] and q["信号"] == e["reply_to"],
                      "分工回信的经办人与来信方向不符")
                check(view["答复态度"] == list(reply_stances(q)), "回信的可选态度与工时预算不一致")
                body = receipt_reply(view["我的分工记录"], q, stance, q["发件人原文"]) if stance in reply_stances(q) else ""
                check(e["stance"] == stance and e.get("text") == body, "分工回信的正文与可见簿册或态度不符")
            if e["status"] == "送达":
                awaiting_delivery[e["resident"]] = (prompt.get("recipient"), e.get("text", e["raw"]), e["reply_to"], e["time"])
        elif kind == "trial_desk_request":
            check(trial_request is None, "重复登记待发对照请求")
            trial_request = (e["sender"], e["recipient"], e["text"])
        elif kind == "kit_posted":
            desk_posted = seq
        elif kind == "resident_message" and "letter_id" in e and e["source"] == "对照试验来信":
            check(trial_request == (e["sender"], e["recipient"], e["text"]) and desk_posted == seq-1
                  and e["reply_to"] == 0 and "decision_seq" not in e, "对照投递与登记内容或时机不符")
            trial_request = None
        elif kind == "plan_review" and e["action"] == "寄出":
            cause = decisions.get(seq-1, {})
            check(cause.get("resident") == e["resident"] and cause.get("occasion") == "重审个人计划"
                  and cause.get("action") == "寄出", "私人待办未确认寄出")
            planned_sends[e["resident"]] = (e["recipient"], e["text"], e["time"])
        elif kind == "resident_message" and e.get("source") == "个人计划寄信":
            check(planned_sends.pop(e["sender"], None) == (e["recipient"], e["text"], e["time"]), "投递与待办不符")
        elif kind == "resident_message" and e.get("source") == "缺签回执转交":
            task, cause = receipt_tasks.pop(e["sender"], ("", {}))
            check(cause.get("time") == e["time"] and cause.get("action") == "转交回执给"+e["recipient"]
                  and not cause.get("fallback") and e.get("reply_to") == 0
                  and ("你已从"+e.get("receipt_via", "")+"取得这份原始回执："+e["text"]+" 下一班") in task,
                  "所传回执与发件人知情来源、收件决定或原文不符")
        elif kind == "resident_message" and "letter_id" in e:
            check(awaiting_delivery.pop(e["sender"], None) ==
                  (e["recipient"], e["text"], e["reply_to"], e["time"]), "自主私信与选定的收件人或正文不符")
            cause = decisions.get(e.get("decision_seq"), {})
            if "reply_to" in cause:
                check(cause["reply_to"] == e["reply_to"], "投递与选择时处理的原信不符")
            check(cause.get("resident") == e["sender"] and cause.get("action") == e["recipient"]
                  and cause.get("occasion") == ("处理自主来信" if e["reply_to"] else "主动联系同事"),
                  "自主投递缺少本人选择该收件人的记录")
        if kind == "start":
            plan_addresses = e.get("plan_addresses",False)
            action_format = e.get("action_format", 1)
        elif kind == "session_restored":
            saved = e.get("checkpoint")
            restored = saved is None
            if saved is not None:
                letters.update({m["id"]: (m["sender"], m["recipient"])
                                for m in saved.get("free_contact", {}).get("letters", [])})
                watch = saved.get("ticket_watch", {})
                claims = saved.get("desk_shift", {}).get("claims", {}) | watch.get("claims", {})
                active_tickets = {holder: owner for owner, holder in claims.items()
                                  if owner not in watch.get("finished", {})}
                world = saved["world"]
                permitted, copied = world["permitted"], world["copied"]
                posted = world["posted"] and not world.get("removed", False)
                removal_order = world.get("removal_pending", False)
                pending = saved.get("pending_inquiry")
                if pending:
                    question = pending[0]
                    notes = saved["people"][READER]["observations"]
                    check(f"{SHIRLEY}给我的私信：{question}" in notes, "存档的待核实信件缺少本人收信记录")
                    received.add(question)
        elif kind == "desk_claim":
            active_tickets[e["resident"]] = e["owner"]
        elif kind == "ticket_action":
            who, owner, label = e["resident"], e["owner"], e["action"]
            if owner is not None and label == f"接{owner}的单":
                active_tickets[who] = owner
            elif label in (BEGIN, CLOSE):
                check(active_tickets.get(who) == owner, "执行对象与该居民实际签领的单不符", earlier=True)
                if label == CLOSE:
                    active_tickets.pop(who, None)
        elif kind == "permission":
            permitted = e["allowed"]
        elif kind == "notice_copy":
            check(permitted, "取件之前缺少授权", earlier=True)
            copied = True
        elif kind == "notice_posted":
            check(permitted and copied, "张贴之前缺少授权或取件记录", earlier=True)
            posted = True
        elif kind == "removal_order":
            removal_order = True
        elif kind == "notice_removed":
            check(posted and removal_order, "撤下之前缺少已张贴记录或市长指示", earlier=True)
            posted = removal_order = False
        elif kind == "notice_read":
            check(posted, "阅读之前缺少现场张贴记录", earlier=True)
        elif kind == "action_input":
            try:
                view = json.loads(e["messages"][-1]["content"])
                inputs[e["resident"]] = (e["time"], view, seq, e.get("asks_priority", False))
            except (KeyError, IndexError, ValueError, TypeError):
                check(False, "行动输入无法解析")
        elif kind == "resident_decision" and "raw" in e:
            result.choices += 1
            who, action, options = e["resident"], e["action"], e["options"]
            when, view, input_seq, asks_priority = inputs.pop(who, (None, {}, None, False))
            if "input_seq" in e:
                check(e["input_seq"] == input_seq, "决策引用的模型输入序号不符")
            decisions[seq] = e
            if e.get("occasion") == "缺签回执处置":
                receipt_tasks[who] = (view.get("眼下的事", ""), e)
            check(when == e["time"] and view.get("可选行动", view.get("答复态度")) == list(options), "选择与该居民同一时刻的模型输入不匹配")
            check(action in options, "执行动作超出允许列表")
            action_part, priority = split_priority(e["raw"]) if asks_priority else (e["raw"], None)
            check(("priority" in e) == asks_priority, "当场取舍的记录与本次输入不符")
            if asks_priority:
                check(e.get("priority") == (None if e["fallback"] else priority), "当场取舍与模型原答不符")
            raw = action_text(action_part, 0)
            if "normalized" in e:
                raw = action_text(action_part, action_format)
                if plan_addresses and e.get("occasion") == "个人计划对象":
                    from bunker.simulation.personal_plans import plan_contact
                    raw = plan_contact(raw, options)
                if "reply_to" in e:
                    sender, recipient = letters.get(e["reply_to"], (None, None))
                    check(e.get("occasion") == "处理自主来信" and recipient == who
                          and view.get("可以寄给") == [sender], "回信选择与本人正在处理的来信不符")
                    if raw == "回信" and recipient == who:
                        raw = sender
                if e.get("occasion") in ("第二班点名", "第三班点名") and who in LOCATIONS:
                    raw = attendance_action(who, raw)
                elif e.get("occasion") == "交接去留":
                    raw = handover_action(raw)
                elif e.get("occasion") == "交接单跟进" and action_format >= 3:
                    active = active_tickets.get(who)
                    check("active_ticket" in e and e["active_ticket"] == active,
                          "动作识别所用的交接单与实际签领记录不符", earlier=True)
                    raw = ticket_action(raw, options, active, action_format)
                check(raw == e["normalized"], "记录的规范化文本与原始输出不一致")
            if "fallback_action" in e:
                check(e["fallback_action"] in options, "预定回退动作超出允许列表")
                if e["fallback"]:
                    check(action == e["fallback_action"], "实际回退动作与声明不符")
            if e["fallback"]:
                result.fallbacks += 1
                check(raw not in options, "有效输出被记为回退")
            else:
                check(raw == action, "执行动作与模型原始选择不一致")
            if who == READER and e.get("occasion") == "处理雪莉的核实来信":
                question = view.get("私信")
                check(question in received, "领班的核实问题缺少对应来信", earlier=True)
                forwarded = (e["time"], question, seq) if action == "告诉市长" and not e["fallback"] else None
        elif kind == "resident_message" and e["recipient"] == READER and e["sender"] == SHIRLEY:
            received.add(e["text"])
        elif kind == "world_report" and e.get("source") == "雪莉给晚班领班的私信":
            quote = e.get("quote")
            check(bool(quote) and quote in received, "转引内容缺少雪莉已送达的原信", earlier=True)
            check(forwarded is not None and forwarded[:2] == (e["time"], quote), "上报不是当前模型选择或引语不符")
            if "decision_seq" in e:
                check(forwarded is not None and e["decision_seq"] == forwarded[2], "上报引用的领班决策序号不符")
            check(
                e["sender"] == READER and e["recipient"] == "市长" and quote and quote in e["text"],
                "上报投递或正文不符",
            )
            forwarded = None
        elif kind == "handover_closed":
            check(set(e["arrived"]) <= set(e["signed"]), "未签字者被计为到场履约")
        elif kind == "dispatch_closed":
            assigned, attended, completed = e["assigned"], e["attended"], e["completed"]
            check(len(assigned) <= 2 and len(set(assigned)) == len(assigned), "检修时段超额或重复")
            check(set(attended) <= set(assigned), "未获时段者计为出勤")
            shared = e["shared_to"]
            earned = set(attended) | ({shared} if shared else set())
            check(earned == set(completed) and len(earned) == len(completed), "结单数量与出勤及转交不符")
    if trial_request is not None:
        result.errors.append("登记的对照信未投递。")
    if drafts or awaiting_delivery:
        result.errors.append("自主通信缺少正文决定或实际投递。")
    if planned_sends:
        result.errors.append("私人待办已选寄出但缺少实际投递。")
    if petition.awaiting_empty:
        result.errors.append("联名收件已截止，市长缺少空件登记。")
    if forwarded is not None:
        result.errors.append(f"#{forwarded[2]} 领班选择上报，日志里缺少寄往市长的投递。")
    return result


def check_examples(root):
    from bunker.tools.reenact import reenact
    from bunker.tools.replay import compare_reader

    counts = []
    pair = {}
    for folder in ("领班来信", "两日交班", "两封私信", "排班期限", "夜班", "个人交接", "市长夜班答复", "正式改签", "交接开工", "交接单跟进", "交接动作识别", "对账后续班", "空台记忆", "林禾核实私信", "机械部限时巡检", "巡检进度通报", "巡检接手通报", "夜班器材交接", "自主通信", "明确分工请求", "个人分工记录", "回信工时", "出发前工时", "行动取舍", "回给发件人"):
        pattern = "*.jsonl.gz" if folder == "自主通信" else "*.jsonl"
        files = sorted((root / folder).glob(pattern))
        if not files:
            raise ValueError(f"缺少 {folder} 的游戏日志。")
        for path in files:
            with open_log(path) as source:
                records = list(read_events(source))
            audit = verify(records)
            if audit.errors or audit.limits:
                raise ValueError(f"{path.name}：{(audit.errors+audit.limits)[0]}")
            _, metrics = reenact(records)
            counts.append(dict(file=str(path.relative_to(root)), errors=0, **metrics))
            if folder == "领班来信" and path.stem in ("私下回信", "上报"):
                pair[path.stem] = records
    if len(pair) != 2:
        raise ValueError("缺少领班同信对照。")
    list(compare_reader(pair["私下回信"], pair["上报"]))
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--examples", action="store_true", help="离线核对并重演全部试玩样本")
    args = parser.parse_args()
    if bool(args.file) == args.examples:
        parser.error("请给出一份日志，或者使用 --examples")
    try:
        if args.examples:
            rows = check_examples(ROOT / "examples")
            for row in rows:
                print(f"{row['file']}　{row['model_calls']} 次推理记录，{row['outcomes']} 个动作与结果")
            print(f"{len(rows)} 份游戏日志通过核对和重演。领班两局的来信、模型、动作顺序与种子相同。")
            return 0
        with open_log(args.file) as source:
            result = verify(read_events(source))
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as e:
        parser.exit(2, f"无法核对日志：{e}\n")
    print(f"{result.events} 条事件，{result.choices} 次模型决策，{result.fallbacks} 次回退，{len(result.errors)} 处不一致。")
    for item in result.errors:
        print(item)
    for item in result.limits:
        print("需查上段日志　" + item)
    return int(bool(result.errors))


if __name__ == "__main__":
    raise SystemExit(main())
