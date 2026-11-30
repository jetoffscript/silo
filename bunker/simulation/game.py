"""地堡游戏时钟、居民私信、模型决策和市长命令。"""
from copy import copy
from datetime import timedelta

import hashlib
import json
import re

from bunker.paths import ROOT
from bunker.simulation.council import Council, HEARINGS, INVITE_ONLY, WITH_REPORT
from bunker.simulation.dispatch import Dispatch, MORNING, dispatch_targets
from bunker.simulation.handover import DELEGATES, Handover, RELIEF, WITH_COPY, WITHOUT_COPY
from bunker.agents.inference import ACTION_FORMAT, PRIORITY_FORMAT, action_text, split_priority
from bunker.simulation.night import Night, attendance_action
from bunker.simulation.personal_night import PersonalNight
from bunker.simulation.ticket_watch import TicketWatch, ticket_action
from bunker.simulation.desk_shift import DeskShift, handover_action
from bunker.simulation.revision import Revision, AMEND, ORDERS as REVISION_ORDERS
from bunker.simulation.petition import Petition, WINDOW
from bunker.simulation.pump_round import PumpRound, ORDERS as PUMP_ORDERS
from bunker.simulation.term import Term, DURATIONS
from bunker.simulation.world import ROSTER
from bunker.agents.memory import correspondence, recall
from bunker.simulation.world import (
    ARCHIVIST,
    DEFAULT_PROFILES,
    DOCUMENT,
    FIRST_SIGNED_ANSWER,
    FarmWorld,
    REMOVE_NOTICE,
    READER,
    SHIRLEY,
    WORKER,
)


from bunker.simulation.personal_plans import PersonalPlans, plan_contact
from bunker.simulation.receipt_copy import ReceiptFollowup
from bunker.simulation.free_contact import FreeContact
from bunker.simulation.work_timing import departure_budget
from bunker.simulation.work_account import with_account, work_account, reply_stances, receipt_reply


def rules_digest():
    digest = hashlib.sha256()
    for name in (
        "bunker/simulation/checkpoint.py",
        "bunker/simulation/council.py",
        "bunker/simulation/dispatch.py",
        "bunker/simulation/game.py",
        "bunker/simulation/personal_plans.py",
        "bunker/simulation/receipt_copy.py",
        "bunker/simulation/free_contact.py",
        "bunker/simulation/work_account.py",
        "bunker/simulation/work_timing.py",
        "bunker/simulation/duty_site.py",
        "bunker/simulation/handover.py",
        "bunker/agents/http_model.py",
        "bunker/agents/inference.py",
        "bunker/agents/memory.py",
        "bunker/simulation/night.py",
        "bunker/simulation/personal_night.py",
        "bunker/simulation/night_reply.py",
        "bunker/simulation/revision.py",
        "bunker/simulation/desk_shift.py",
        "bunker/simulation/ticket_watch.py",
        "bunker/simulation/pump_round.py",
        "bunker/simulation/kit_desk.py",
        "bunker/simulation/petition.py",
        "bunker/cli.py",
        "data/roster.json",
        "bunker/simulation/term.py",
        "bunker/simulation/world.py",
    ):
        digest.update(name.encode() + b"\0")
        digest.update((ROOT / name).read_bytes() + b"\0")
    return "sha256:" + digest.hexdigest()


RULES_DIGEST = rules_digest()
EXAMPLE = "我分别回复两个人。告诉雪莉，是我亲耳听到的；告诉农场值班员，可以贴，把三个问题和我的原话一起贴出来。"
RESIDENTS = {
    "雪莉": ("你在 18 号地堡的机械部工作，认识朱丽叶。", "市长，我想确认：是您亲耳听见朱丽叶说她想出去的吗？"),
    "农场值班员": ("你在 18 号地堡的中层农场值班。", "市长，听说机械部贴了问答。我们还没见到原文，可以抄一份贴在农场门口吗？"),
    READER: ("你是来农场门口交班的领班，平时和机械部的雪莉有联系。", None),
    ARCHIVIST: ("你是上层 IT 部的档案值班员，负责核验值班记录。", None),
}
RESIDENTS.update({n: (f"你在{r['部门']}担任{r['岗位']}。", None) for n, r in ROSTER.items() if n not in RESIDENTS})
ADDRESS = r"(?:告诉|回复|给)\s*(?:中层)?(" + "|".join(map(re.escape, RESIDENTS)) + r")\s*[,，:：]"
HELP = "写法：告诉雪莉，正文；告诉农场值班员，正文。每段一位收件人，用分号分隔。"
REPORT_REPLIES = ("给晚班领班：收到，这封信先留在我们之间。", "给晚班领班：请告诉雪莉你已向我报告。")
SHIRLEY_REPLIES = ("给雪莉：我亲耳听见她说想出去，但记不清逐字原话。", "给雪莉：你先回去值班。")
POSTING_ORDERS = ("给农场值班员：同意张贴。", "给农场值班员：暂缓张贴。")
SHIFT_MINUTE = 5  # 第一天 13:10
SHIFT_END = SHIFT_MINUTE + 2
QUOTED_TEXT = re.compile(r"""[“「『"‘']([^”」』"’']+)[”」』"’']""")
COMPLETION_CLAIM = re.compile(r"已(?:经)?(?:签字|联署|到场|出勤|上报|张贴|签收|交接)|(?:交接|交班|联检|检修)(?:已(?:经)?)?完成")


CUSTODY_CLAIM = re.compile(
    r"(?:记录|逐字稿|原件|档案).{0,8}(?:(?:已|仍|还|就|正)?在(?:我|你|他|她|办公室|档案室)|" r"(?:已经?|妥善).{0,6}(?:保存|存档|保管|移交|销毁))"
)
VOCATIVES = {**{name: name for name in RESIDENTS}, "领班": READER}


DELIMITERS = re.compile(r"[；;\n]|[。，,]\s*(?=(?:然后|再|并)?(?:告诉|回复|给)[^，,:：；;]{1,16}[，,:：])")
QUOTE_PAIRS = {"「": "」", "『": "』", "“": "”", "‘": "’", '"': '"', "'": "'"}


def outside_quotes(text):
    """Keep offsets while hiding quoted letters, punctuation and apparent addresses."""
    visible = []
    stack = []
    slashes = 0
    for i, char in enumerate(text):
        escaped = slashes % 2 == 1
        slashes = slashes + 1 if char == "\\" else 0
        if escaped and char in ('"', "'"):
            if not stack:
                raise ValueError("请用一对「」圈起含有转义引号的正文。")
            visible.append("□")
            continue
        apostrophe = (
            char in ("'", "’")
            and 0 < i < len(text) - 1
            and text[i - 1].isascii()
            and text[i - 1].isalnum()
            and text[i + 1].isascii()
            and text[i + 1].isalnum()
        )
        if apostrophe:
            visible.append("□" if stack else char)
        elif stack and char == stack[-1]:
            visible.append("□")
            stack.pop()
        elif char in QUOTE_PAIRS:
            visible.append("□")
            stack.append(QUOTE_PAIRS[char])
        elif char in ("」", "』", "”", "’"):
            raise ValueError("引号不成对。请把要引用的整段私信用一对「」圈起来。")
        else:
            visible.append("□" if stack else char)
    if stack:
        raise ValueError("引号尚未闭合。请补齐后再发送。")
    return "".join(visible)


def parse_letters(command):
    text = re.sub(r"^我?分别回复(?:两个人|两人)[。:：，,]\s*", "", command.strip())
    visible = outside_quotes(text)
    start = 0
    parts = []
    for match in DELIMITERS.finditer(visible):
        parts.append(text[start : match.start()])
        start = match.end()
    parts.append(text[start:])
    letters = []
    for part in parts:
        match = re.fullmatch(r"(?:然后|再|并)?" + ADDRESS + r"\s*(.+)", part.strip(), re.DOTALL)
        if not match or not match[2].strip() or re.search(ADDRESS, outside_quotes(match[2])):
            raise ValueError(HELP)
        letters.append((match[1], match[2].strip()))
    return letters


def foreman_opinion(trust):
    if trust < 30:
        return "很不信任她，对她打听此事的用意有疑虑"
    if trust >= 70:
        return "很信任她，相信她是真心想核对消息"
    return "尚未建立牢固信任"


class Game:
    def __init__(
        self,
        respond,
        log,
        profile=DEFAULT_PROFILES,
        trace=False,
        decision_seed=None,
        *,
        action_format=ACTION_FORMAT,
        historical=False,
        night_rules=2,
        duty_followup=True,
        desk_memory=True,
        pump_enabled=True,
        pump_progress=True,
        pump_assignment=True,
        kit_duty=True,
        free_contact=False,
        work_accounts=True,
        reply_timing=True,
        departure_timing=True,
        decision_priorities=True,
        threaded_replies=True,
        personal_plans=False, plan_addresses=True,
        receipt_followup=False, receipt_copy=False,
        duty_site="机械部",
    ):
        self.plan_addresses = plan_addresses
        self.personal_plans = personal_plans
        self.plans = PersonalPlans()
        self.receipt_followup = receipt_followup
        self.receipt = ReceiptFollowup(copy=receipt_copy)
        self.respond = respond
        self.log = log
        self.seq = 0
        self.turn_number = 0
        self.minutes = 0
        self.trace = trace
        self.decision_seed = decision_seed
        self.action_format = action_format
        self.duty_followup = duty_followup
        self.desk_memory = desk_memory
        self.kit_duty = kit_duty
        self.pump_assignment = pump_assignment
        self.pump_progress = pump_progress
        self.pump_enabled = pump_enabled
        self.work_accounts = work_accounts
        self.reply_timing = reply_timing and work_accounts
        self.decision_priorities = decision_priorities
        self.threaded_replies = threaded_replies
        self.departure_timing = departure_timing and self.reply_timing
        self.contact = FreeContact(enabled=free_contact)
        self.pump = PumpRound(department=duty_site)
        self.world = FarmWorld(self.emit, profile, historical)
        self.handover = Handover()
        self.dispatch = Dispatch()
        self.council = Council()
        self.petition = Petition()
        self.term = Term()
        self.revision = Revision()
        self.desk_shift = DeskShift()
        self.ticket_watch = TicketWatch()
        self.night = PersonalNight() if night_rules == 2 else Night()
        self.pending_reader_inquiry = None
        self.reader_deferred_view = None
        self.reports = []
        self.history = {}
        self.mayor_mail = []
        self.cached_menu = None
        for name, (role, question) in RESIDENTS.items():
            if name not in self.world.people:
                continue
            if question:
                self.record_mail(name, "市长", question, "opening")
            instructions = (
                f"你是{name}。{role} 你在用私信和市长交谈。对方来信中的“我”指市长，回信时称对方为“您”。"
                "只用自己这段对话里的消息。你先提了问题，现在读到市长的答复。"
                "用一句中文向市长确认你从最新来信中明白了什么。获准做事时用将来时。不要自我介绍、虚构细节或代替市长说话。"
            )
            if "初始属性" in ROSTER[name]:
                instructions = f"你是{name}。{role} 你在给市长回私信。只依据自己的通信和经历简短回复。"
            self.history[name] = [
                {"role": "system", "content": instructions},
            ]
            if question:
                self.history[name].append({"role": "assistant", "content": question})

    def record_start(self, model, revision, *, resumed_from=None, backend="MLX 本地推理"):
        self.emit(
            "start",
            model=model,
            revision=revision,
            backend=backend,
            decision_seed=self.decision_seed,
            rules_digest=RULES_DIGEST,
            personal_plans=self.personal_plans, plan_addresses=self.plan_addresses,
            receipt_followup=self.receipt_followup, receipt_copy=self.receipt.copy,
            action_format=self.action_format,
            duty_followup=self.duty_followup,
            desk_memory=self.desk_memory,
            pump_enabled=self.pump_enabled,
            pump_progress=self.pump_progress,
            pump_assignment=self.pump_assignment,
            kit_duty=self.kit_duty,
            free_contact=self.contact.enabled,
            work_accounts=self.work_accounts,
            reply_timing=self.reply_timing,
            departure_timing=self.departure_timing,
            decision_priorities=self.decision_priorities,
            threaded_replies=self.threaded_replies,
            duty_site=self.pump.department,
            night_rules=getattr(self.night, "routine_version", 1),
        )
        self.emit(
            "world_start",
            residents={
                name: {"location": p.location, **p.attributes()} for name, p in self.world.people.items()
            },
        )
        if resumed_from is not None:
            from bunker.simulation.checkpoint import snapshot

            self.emit(
                "session_restored", source=str(resumed_from), at=self.clock(), checkpoint=snapshot(self)
            )
        else:
            for name, (_, question) in RESIDENTS.items():
                if question:
                    self.emit("opening", sender=name, recipient="市长", text=question)

    def clock(self, offset=0):
        minute = timedelta(hours=13, minutes=5 + self.minutes + offset)
        return f"第 {1 + minute.days} 天 {minute.seconds // 3600:02d}:{minute.seconds // 60 % 60:02d}"

    def record_mail(self, sender, recipient, text, kind):
        self.mayor_mail.append(
            {"from": sender, "to": recipient, "text": text, "kind": kind, "time": self.clock()}
        )

    def emit(self, event, **fields):
        self.seq += 1
        timestamp = self.clock()
        if self.desk_memory and event in ("delivered", "resident_message"):
            self.ticket_watch.receive(self, fields["recipient"], fields["sender"], fields["text"])
        record = dict(seq=self.seq, time=timestamp, event=event, **fields)
        self.log.write(json.dumps(record, ensure_ascii=False) + "\n")
        self.log.flush()
        if self.trace and event in {
            "permission",
            "resident_decision",
            "notice_copy",
            "notice_posted",
            "notice_read",
            "attributes_changed",
            "resident_message",
            "world_report",
        }:
            print(f"[{timestamp}] {event}　{json.dumps(fields, ensure_ascii=False)}", flush=True)
        return self.seq

    def wait(self):
        self.minutes += 1
        self.emit("tick")
        self.world.deliver_report_disclosure()
        report = self.world.step()
        if report:
            self.report_to_mayor(WORKER, report)
        received_copy = self.world.deliver_requested_copy()
        if self.minutes == SHIFT_MINUTE or received_copy:
            self.shirley_action("收到抄件" if received_copy else "换班")
        if self.pending_reader_inquiry:
            question, review_at = self.pending_reader_inquiry
            if self.minutes >= review_at:
                self.reader_action(question)
        question = self.world.after_mayor_reply()
        if question:
            self.pending_reader_inquiry = (question, self.minutes + 1)
            self.reader_deferred_view = None
        self.handover.step(self)
        self.dispatch.step(self)
        self.council.step(self)
        self.petition.step(self)
        self.term.step(self)
        if self.pump.opened >= 0:
            self.pump.settle(self)
        self.contact.step(self)
        self.night.step(self)
        self.pump.step(self)
        self.revision.step(self)
        self.ticket_watch.step(self)
        self.desk_shift.step(self)
        if self.receipt_followup:
            self.receipt.step(self)
        if self.personal_plans:
            self.plans.step(self)

    def report_to_mayor(self, sender, text, **evidence):
        self.reports.append((sender, text))
        self.record_mail(sender, "市长", text, "world_report")
        self.history[sender].append({"role": "assistant", "content": text})
        self.emit("world_report", sender=sender, recipient="市长", text=text, **evidence)

    def deliver_mayor_letter(self, name, text, *, kind="delivered"):
        self.history[name].append({"role": "user", "content": text})
        self.record_mail("市长", name, text, kind)
        metadata = {} if kind == "delivered" else {"kind": kind}
        self.emit("delivered", sender="市长", recipient=name, text=text, **metadata)

    def shirley_action(self, occasion):
        person = self.world.people[SHIRLEY]
        mail = self.history[SHIRLEY][1:]
        last_letter = next((m["content"] for m in reversed(mail) if m["role"] == "user"), None)
        read_document = self.world.copy_delivered or SHIRLEY in self.world.seen
        options = []
        if self.world.can_request_copy():
            options.append("向领班索取抄件")
        if last_letter or read_document:
            options.append("追问市长")
        options.append("继续值班")
        view = {
            "时机": occasion,
            "地点": person.location,
            "属性": person.attributes(),
            "与市长的通信": correspondence(mail, occasion),
            "个人经历": recall(person.observations, occasion),
            "可选行动": options,
        }
        messages = [
            {
                "role": "system",
                "content": "你是机械部的雪莉，认识朱丽叶。根据此刻所知、忧虑、信任和精力，" "选择下一步最值得做的事。只能从可选行动中选一项，",
            },
            {"role": "user", "content": json.dumps(view, ensure_ascii=False)},
        ]
        choice, _, decision_seq = self.decide(SHIRLEY, occasion, messages, options, "继续值班", legacy_format="只输出行动名称。")
        if choice == "向领班索取抄件":
            self.world.request_copy(decision_seq=decision_seq)
        elif choice == "追问市长":
            if read_document:
                source, quote = DOCUMENT, FIRST_SIGNED_ANSWER
                text = f"市长，我读到您的第一条答复是「{quote}」您还记得朱丽叶当时说的原话吗？"
            else:
                source, quote = "市长给雪莉的私信", last_letter
                text = f"市长，您在信里写的是「{quote}」。关于我先前问的事，您还记得哪些细节？"
            self.report_to_mayor(SHIRLEY, text, source=source, quote=quote, decision_seq=decision_seq)
            self.world.question_pending = True
        else:
            person.observations.append("我继续在机械部值班。")

    def choose_action(self, name, occasion, messages, options, fallback):
        choice, _, _ = self.decide(name, occasion, messages, options, fallback)
        return choice

    def decide(self, name, occasion, messages, options, fallback, *, reply_to=None, legacy_format=""):
        if fallback not in options:
            raise ValueError("回退动作必须位于当前允许列表内。")
        instruction = PRIORITY_FORMAT if self.decision_priorities else legacy_format
        if instruction:
            if messages and messages[0]["role"] == "system":
                system = dict(messages[0], content=messages[0]["content"] + instruction)
                messages = [system, *messages[1:]]
            else:
                messages = [{"role": "system", "content": instruction}, *messages]
        messages = with_account(self, name, messages, focus=reply_to)
        priority_format = {"asks_priority": True} if self.decision_priorities else {}
        input_seq = self.emit("action_input", resident=name, messages=messages, **priority_format)
        sampling = {}
        try:
            if self.decision_seed is None:
                raw = self.respond(messages).strip()
            else:
                # Pair the same opportunity across worlds, even if mail generation counts differ.
                key = f"{self.decision_seed}/{self.minutes}/{name}/{occasion}".encode()
                seed = int.from_bytes(hashlib.sha256(key).digest()[:4], "big")
                sampling = {"seed": seed, "temperature": 1.0}
                raw = self.respond.sample_action(messages, seed).strip()
        except Exception as error:
            self.emit("model_error", resident=name, detail=str(error))
            raw = ""
        context = {}
        action, priority = split_priority(raw) if self.decision_priorities else (raw, None)
        normalized = action_text(action, self.action_format)
        if self.threaded_replies and occasion == "处理自主来信":
            original = self.contact.incoming(name, reply_to)
            if original is not None:
                context["reply_to"] = original["id"]
                if normalized == "回信":
                    normalized = original["sender"]
        if occasion in ("第二班点名", "第三班点名"):
            normalized = attendance_action(name, normalized)
        elif occasion == "交接去留":
            normalized = handover_action(normalized)
        elif occasion == "交接单跟进" and self.action_format >= 3:
            active = self.ticket_watch.active_ticket(self.desk_shift, name)
            context["active_ticket"] = active
            normalized = ticket_action(normalized, options, active, self.action_format)
        if self.plan_addresses and occasion == "个人计划对象":
            normalized = plan_contact(normalized, options)
        choice = normalized
        valid = choice in options
        if self.decision_priorities:
            context["priority"] = priority if valid else None
        if not valid:
            choice = fallback
        decision_seq = self.emit(
            "resident_decision",
            resident=name,
            occasion=occasion,
            action=choice,
            input_seq=input_seq,
            options=options,
            raw=raw,
            normalized=normalized,
            fallback=not valid,
            fallback_action=fallback,
            **context,
            **sampling,
        )
        return choice, valid, decision_seq

    def civic_decision(self, name, occasion, task, options, fallback, *, compare_departure=False):
        person = self.world.people[name]
        view = {
            "工作": task,
            "地点": person.location,
            "属性": person.attributes(),
            "我的市长通信": correspondence(self.history[name][1:], task),
            "个人经历": recall(person.observations, task),
            "可选行动": options,
        }
        if compare_departure and self.departure_timing:
            view["出发前工时"] = departure_budget(self, name)
        self.contact.offer(self, name, task)
        letters = self.contact.local(name)
        if letters:
            view["本班自主通信"] = [[m["sender"], m["recipient"], m["text"]] for m in letters[-4:]]
        messages = [
            {"role": "system", "content": f"你是{name}，正在做{occasion}的决定。根据自己的职责、往来与精力选一项，"},
            {"role": "user", "content": json.dumps(view, ensure_ascii=False)},
        ]
        return self.decide(name, occasion, messages, options, fallback, legacy_format="只输出行动名称。")

    def reader_action(self, question):
        person = self.world.people[READER]
        options = ["私下回信", "先不回", "告诉市长"]
        view = {
            "来信人": SHIRLEY,
            "私信": question,
            "地点": person.location,
            "我对来信人的看法": foreman_opinion(person.trust[SHIRLEY]),
            "属性": person.attributes(),
            "个人经历": recall(person.observations, question),
            "与市长的通信": correspondence(self.history[READER][1:], question),
            "可选行动": options,
        }
        messages = [
            {
                "role": "system",
                "content": "你是晚班领班。现在要处理雪莉的私信。信任以 0 到 100 表示。"
                "你倾向于私下帮助信赖的同事。如果顾虑较多又不信任来信人，你倾向于让市长知情。"
                "精力不足或拿不定主意时，你倾向于先搁置这封信。结合你对雪莉本人的看法选择，",
            },
            {"role": "user", "content": json.dumps(view, ensure_ascii=False)},
        ]
        view_hash = hashlib.sha256(messages[-1]["content"].encode()).hexdigest()
        if self.decision_seed is None and self.reader_deferred_view == view_hash:
            self.pending_reader_inquiry = (question, self.minutes + 3)
            self.emit("inquiry_unchanged", resident=READER, reason="本人所见与上次暂缓时相同", retry_in_minutes=3)
            return
        choice, valid, decision_seq = self.decide(READER, "处理雪莉的核实来信", messages, options, "先不回", legacy_format="只输出一个行动名称。")
        if choice == "先不回":
            self.reader_deferred_view = view_hash if valid else None
            self.pending_reader_inquiry = (question, self.minutes + 3)
            note = "我已把雪莉这封核实来信留到稍后处理。"
            if note not in person.observations:
                person.observations.append(note)
            self.emit("inquiry_deferred", resident=READER, retry_in_minutes=3, decision_seq=decision_seq)
            return
        self.pending_reader_inquiry = None
        self.reader_deferred_view = None
        if choice == "告诉市长":
            self.report_to_mayor(
                READER,
                f"市长，雪莉私下问我：「{question}」",
                source="雪莉给晚班领班的私信",
                quote=question,
                decision_seq=decision_seq,
            )
            self.world.report_status = "待批复"
        else:
            text = "我能核对的是农场门口那份署名问答，手里没有另外的逐字记录。" if READER in self.world.seen else "我手里没有她当时说话的逐字记录。"
            self.world.private_message(READER, SHIRLEY, text, "领班的个人观察", decision_seq=decision_seq)

    def council_orders(self):
        if self.petition.pending:
            return []
        orders = self.council.orders(self.dispatch)
        if self.petition.eligible(self.council):
            orders.append(WINDOW)
        return orders + self.term.orders(self.council) + self.revision.orders(self) + self.pump.orders(self)

    def pending_orders(self):
        orders = self.council_orders() + self.dispatch.orders(self.minutes) + self.handover.orders()
        if self.world.report_status == "待批复":
            orders.extend(REPORT_REPLIES)
        elif self.world.report_status == "已保密":
            orders.append(REPORT_REPLIES[1])
        if self.world.question_pending:
            orders.extend(SHIRLEY_REPLIES)
        if self.minutes < MORNING:
            if self.handover.closed:
                orders.append("下一天")
            if not self.world.posted:
                orders.extend(POSTING_ORDERS)
            elif not self.world.removed:
                orders.append("给农场值班员：撤下公告。")
        return orders

    def suggest_options(self):
        if self.dispatch.closed:
            return self.council_orders()
        key = (len(self.mayor_mail), tuple(self.pending_orders()))
        if self.cached_menu is not None and key == self.cached_menu[0]:
            options = list(self.cached_menu[1])
            self.emit("menu_reused", options=options)
            return options
        model_available = True
        threads = {}
        last_received = {}
        for i, mail in enumerate(self.mayor_mail):
            incoming = mail["to"] == "市长"
            name = mail["from"] if incoming else mail["to"]
            if incoming:
                last_received[name] = i
            threads.setdefault(name, []).append(
                {"role": "user" if incoming else "assistant", "content": mail["text"]}
            )

        contacts = sorted(last_received, key=last_received.get)
        # Give an older correspondent a reply, then offer two decisions on the newest letter.
        drafts = [(contacts[0], "我会先核实"), (contacts[-1], "可以，"), (contacts[-1], "先别急，")]
        options = []
        if self.dispatch.orders(self.minutes):
            options = self.dispatch.orders(self.minutes)[:3]
            drafts = []
        elif self.handover.closed and self.minutes < MORNING:
            options = ["下一天"]
            drafts = drafts[:2]
        elif self.handover.orders():
            options = self.handover.orders()
            drafts = drafts[: max(0, 3 - len(options))]
        elif self.world.report_status == "待批复":
            options = list(REPORT_REPLIES)
            drafts = drafts[:1]
        elif self.world.question_pending:
            options = list(SHIRLEY_REPLIES)
            drafts = drafts[:1]
        for name, opening in drafts:
            messages = [
                {"role": "system", "content": "你是地堡市长。给居民的私信写一句简短的中文答复，根据对方确实说过的事情决定下一步。不要虚构经历。"},
                *correspondence(threads[name][-12:], threads[name][-1]["content"]),
                {"role": "assistant", "content": opening},
            ]
            if hasattr(self.respond, "prepare_messages"):
                messages = self.respond.prepare_messages(messages)
            self.emit("menu_input", recipient=name, messages=messages)
            try:
                body = self.respond(messages).strip()
            except Exception as error:
                model_available = False
                self.emit("menu_error", recipient=name, detail=str(error))
                break
            self.emit("menu_draft", recipient=name, text=body)
            if not body or body == opening or len(body.splitlines()) != 1:
                continue
            quotes = QUOTED_TEXT.findall(body)
            if any(not any(quote in m["content"] for m in threads[name]) for quote in quotes):
                self.emit("menu_rejected", recipient=name, reason="引语在双方通信里没有出处", text=body)
                continue
            clauses = re.split(r"[，,。；;！!]", body)
            if any(VOCATIVES.get(c.strip(), name) != name for c in clauses):
                self.emit("menu_rejected", recipient=name, reason="称呼与实际收件人不同", text=body)
                continue
            receipts = [m["content"] for m in threads[name] if m["role"] == "user"]
            if any(
                (COMPLETION_CLAIM.search(c) or CUSTODY_CLAIM.search(c) or re.search(r"我已(?:经)?安排好", c))
                and not re.search(r"[？?]|吗$", c)
                and not any(c in receipt for receipt in receipts)
                for c in clauses
            ):
                self.emit("menu_rejected", recipient=name, reason="完成声明没有对应来信", text=body)
                continue
            command = f"给{name}：{body}"
            try:
                letters = parse_letters(command)
            except ValueError:
                continue
            if letters == [(name, body)] and command not in options:
                options.append(command)
        if not options:
            options = self.pending_orders()[:3]
            if options:
                self.emit("menu_fallback", source="市长待办", options=options)
        if model_available:
            self.cached_menu = (key, tuple(options))
        self.emit("menu", options=options)
        return options

    def preview(self, command):
        if command in PUMP_ORDERS:
            if command not in self.pump.orders(self):
                raise ValueError("目前没有可在截止前办理的巡检延期申请。")
            return [f"{command}。审批结果将送到本次巡检的承办人员。"]
        if command in REVISION_ORDERS:
            if command not in self.revision.orders(self):
                raise ValueError("原三班单只可在第二班点名后、第三班交接准备前正式处置一次。")
            return ["签发一班更正单，下分钟送原单各收件人：" + "、".join(self.term.crew) if command == AMEND
                    else "登记维持三班，继续使用各人原先收到的排班单。"]
        if command in DURATIONS:
            if command not in self.term.orders(self.council):
                raise ValueError("需先达成包含机械部的试行一班协议，每份排班单只能签发一次。")
            return [f"{self.clock()}　市长向轮值人员签发{DURATIONS[command]}班的排班单。"]
        if command in (WITH_REPORT, INVITE_ONLY, WINDOW) or command in HEARINGS:
            if command not in self.council_orders():
                raise ValueError("检修结单后可发起议事，再受理一个提出协调申请的部门。")
            if command == WINDOW:
                return [f"{self.clock()}　市长开放联名收件，{self.clock(2)} 截止。"]
            if command in HEARINGS:
                return [f"{self.clock()}　市长 → {HEARINGS[command]}　受理协调。由该部门决定是否提出修订案。"]
            return [f"{self.clock()}　市长 → 三层代表　{command}。三方表态后公布具名纪要。"]
        targets = dispatch_targets(command)
        if targets is not None:
            if not self.dispatch.orders(self.minutes):
                raise ValueError("当前没有可签发的检修时段。")
            return [f"{self.clock()}　市长签发两张时段：08:05 {targets[0]}，08:07 {targets[1]}。"]
        if command in (WITH_COPY, WITHOUT_COPY) or command in RELIEF:
            if command not in self.handover.orders():
                raise ValueError("目前不在交班单传阅窗口内。")
            if command in RELIEF:
                return [f"{self.clock()}　市长 → {RELIEF[command]}　签发唯一的流动替岗名额。"]
            return [f"{self.clock()}　市长 → 农场值班员、雪莉　{command}。两人分别决定是否签字。"]
        if command == "下一天":
            if not self.handover.closed or self.minutes >= MORNING:
                raise ValueError("第一天封单后可以进入次晨。")
            return ["交班单已封存。执行后将进入次日 08:00。"]
        letters = parse_letters(command)
        initial = {name for name in self.history if len(self.history[name]) == 2}
        # Only the permit flags can change between two letters in one command.
        permit = copy(self.world)
        lines = []
        for name, body in letters:
            permission = permit.posting_instruction(name, body, name in initial)
            initial.discard(name)
            report_order = permit.report_instruction(body) if name == READER else None
            if report_order and permit.report_status == "已转告":
                operation = "核对已经送达雪莉的信"
            elif report_order:
                permit.report_status = report_order
                operation = f"安排在{self.clock(1)}由领班本人转告雪莉" if report_order == "待转告" else "领班将来信留在市长与领班之间"
            elif name == WORKER and REMOVE_NOTICE.fullmatch(body):
                operation = "撤下已张贴的问答" if permit.posted and not permit.removed else "核对门口有无问答"
            elif permission is not None and permit.posted:
                operation = "核对已办张贴"
            elif permission is None:
                operation = "私信"
            else:
                permit.permitted, permit.awaiting_confirmation = permission, False
                operation = "授权张贴署名问答" if permission else "暂缓张贴署名问答"
            lines.append(f"{self.clock()}　市长 → {name}　{operation}　{body}")
        return lines

    def turn(self, command):
        if command in PUMP_ORDERS:
            self.preview(command)
            self.turn_number += 1
            self.emit("command", sender="市长", command=command)
            self.pump.rule(self, command)
            self.wait()
            return {}
        if command in REVISION_ORDERS:
            self.preview(command)
            self.turn_number += 1
            self.emit("command", sender="市长", command=command)
            self.revision.issue(self, command)
            self.wait()
            return {}
        if command in DURATIONS:
            self.preview(command)
            self.turn_number += 1
            self.emit("command", sender="市长", command=command)
            self.term.issue(self, command)
            self.wait()
            return {}
        if command in (WITH_REPORT, INVITE_ONLY, WINDOW) or command in HEARINGS:
            self.preview(command)
            self.turn_number += 1
            self.emit("command", sender="市长", command=command)
            if command == WINDOW:
                self.petition.open(self)
            else:
                self.council.invite(self, command)
            self.wait()
            return {}
        try:
            targets = dispatch_targets(command)
        except ValueError as error:
            self.emit("rejected", sender="市长", command=command, reason=str(error))
            raise
        if command == "下一天" or targets is not None:
            next_day = command == "下一天"
            if next_day and not (self.handover.closed and self.minutes < MORNING):
                raise ValueError("第一天 13:30 封单后可以进入次晨。")
            if not next_day and not self.dispatch.orders(self.minutes):
                raise ValueError("当前没有可签发的检修时段。输入“日程”查看时间。")
            self.turn_number += 1
            self.emit("command", sender="市长", command=command)
            if next_day:
                self.minutes = MORNING - 1
                if self.pending_reader_inquiry:
                    self.pending_reader_inquiry = (self.pending_reader_inquiry[0], MORNING + 1)
                self.emit("overnight", reason="下班封存未处理私信，次晨重新开班")
            else:
                self.dispatch.assign(self, targets)
            self.wait()
            return {}
        if command in (WITH_COPY, WITHOUT_COPY) or command in RELIEF:
            if command not in self.handover.orders():
                self.emit("rejected", sender="市长", command=command, reason="不在传阅窗口内")
                raise ValueError("现在无法传阅这份交班单。输入“日程”查看时间。")
            self.turn_number += 1
            self.emit("command", sender="市长", command=command)
            self.handover.circulate(self, command)
            self.wait()
            return {}
        try:
            letters = parse_letters(command)
        except ValueError as error:
            self.emit("rejected", sender="市长", command=command, reason=str(error))
            raise
        self.turn_number += 1
        self.emit("command", sender="市长", command=command)
        receipts = {}
        for name, body in letters:
            awaiting_initial_reply = len(self.history[name]) == 2
            self.deliver_mayor_letter(name, body)
            receipt = self.world.mayor_instruction(name, body, awaiting_initial_reply)
            if isinstance(self.night, PersonalNight):
                reply = self.night.mayor_reply(self, name, body)
                if reply is not None:
                    receipt = reply
            if receipt is not None:
                receipts[name] = receipt

        replies = {}
        for name in dict.fromkeys(name for name, _ in letters):
            latest = self.history[name][-1]["content"]
            messages = [self.history[name][0].copy(), *correspondence(self.history[name][1:], latest)]
            person = self.world.people[name]
            messages[0]["content"] += (
                "\n你目前位于" + person.location + "。个人属性：" + json.dumps(person.attributes(), ensure_ascii=False)
            )
            if person.observations:
                messages[0]["content"] += "\n你的个人经历：\n" + "\n".join(recall(person.observations, latest))
            answer = self.world.witness_answer(
                name, latest, self.handover.attached and name in DELEGATES, self.history[name][1:]
            )
            if answer is not None:
                self.emit(
                    "observation_answer", resident=name, question=messages[-1]["content"], text=answer
                )
            else:
                answer = receipts.get(name)
            if answer is None and self.reply_timing:
                focus = f"市长-{len(self.history[name]) - 1}"
                account = work_account(self, name, focus)
                request = next((r for r in account.get("收到的分工请求", []) if r["信号"] == focus), None)
                if request:
                    choices = reply_stances(request)
                    prompt = [{"role": "system", "content": f"你是{name}。根据个人工作情况决定怎么回复市长，"},
                              {"role": "user", "content": json.dumps({"市长来信": latest, "答复态度": choices}, ensure_ascii=False)}]
                    stance, _, _ = self.decide(name, "回复市长的分工请求", prompt, choices, "暂不承诺", reply_to=focus, legacy_format="只输出一种态度。")
                    answer = receipt_reply(account, request, stance, latest)
            if answer is None:
                messages = with_account(self, name, messages, conversation=True)
                self.emit("model_input", resident=name, messages=messages)
                try:
                    answer = self.respond(messages).strip()
                    if not answer:
                        raise RuntimeError("模型返回空文本")
                except Exception as error:
                    self.emit("model_error", resident=name, detail=str(error))
                    replies[name] = None
                    continue
            self.history[name].append({"role": "assistant", "content": answer})
            self.record_mail(name, "市长", answer, "reply")
            self.emit("reply", sender=name, recipient="市长", text=answer)
            replies[name] = answer
        self.wait()
        return replies
