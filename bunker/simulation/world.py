"""第一天，农场公告。世界状态、个人观察和转述分别记录。"""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from bunker.paths import ROOT


WORKER = "农场值班员"
READER = "晚班领班"
SHIRLEY = "雪莉"
ARCHIVIST = "档案值班员"
GATE = "农场门口"
CORE = (WORKER, READER, SHIRLEY, ARCHIVIST)
ROSTER = json.loads((ROOT / "data" / "roster.json").read_text(encoding="utf-8"))
LOCATIONS = {n: ROSTER[n]["地点"] for n in (*CORE, *(n for n in ROSTER if n not in CORE))}
DEFAULT_PROFILES = ROOT / "data" / "residents.json"
NOTICE = (
    "市长签署的午间问答\n"
    "一、朱丽叶说她想出去。这句话，市长是亲耳听她说的，还是别人告诉您的？——她亲自说的。\n"
    "二、她走过山丘以后，你们还能看见她吗？我问的是你们，不是食堂那块屏幕。——看不到了。\n"
    "三、您的答复能贴在换班板上吗？我下班的时候，想自己读一遍。——可以。"
)
DOCUMENT = "午间署名问答"
FOREMAN_DISCLOSURE = "我把你问逐字记录的事报告给市长了。你应该知道。"
MAYOR_DISCLOSURE = re.compile(
    r"(?:我告诉你[，,]?)?(?:晚班)?领班(?:把你问逐字记录的事(?:情)?(?:报告|上报|转告)给我了|"
    r"(?:已经?|曾)?向我(?:上报|报告)了你问逐字记录的事(?:情)?)[。！!]*"
)
FIRST_SIGNED_ANSWER = NOTICE.splitlines()[1].split("——")[1]


@dataclass
class Resident:
    energy: int
    concern: int
    trust: dict
    location: str
    observations: list = field(default_factory=list)
    priority: str = ""

    def attributes(self):
        values = {"精力": self.energy, "忧虑": self.concern, "信任": self.trust.copy()}
        if self.priority:
            values["工作侧重"] = self.priority
        return values


def load_people(path, historical=False):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw, dict) and ARCHIVIST not in raw:
        raw[ARCHIVIST] = {"精力": 64, "忧虑": 40, "信任": {"市长": 55}}
    if not isinstance(raw, dict) or not set(CORE) <= set(raw) <= set(LOCATIONS):
        raise ValueError("居民配置必须包含雪莉、农场值班员和晚班领班，可另配档案值班员。")
    people = {}
    for name, location in LOCATIONS.items():
        if historical and name not in CORE:
            continue
        try:
            values = raw[name] if name in raw else ROSTER[name]["初始属性"]
            trust = values["信任"]
            energy, concern = values["精力"], values["忧虑"]
            priority = values.get("工作侧重", "")
            if not isinstance(priority, str) or len(priority) > 200:
                raise ValueError("工作侧重格式无效")
            required = {WORKER: "市长", READER: WORKER, SHIRLEY: READER, ARCHIVIST: "市长"}.get(name, "市长")
            if not isinstance(trust, dict) or required not in trust:
                raise ValueError
            if any(type(v) is not int or not 0 <= v <= 100 for v in [energy, concern, *trust.values()]):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"{name}的精力、忧虑及对应的信任值须为 0 至 100 的整数。") from None
        if name == SHIRLEY:
            trust.setdefault("市长", 50)
        if name == READER:
            trust.setdefault(SHIRLEY, 50)
        people[name] = Resident(energy, concern, trust.copy(), location, priority=priority)
    return people


# Recognize direct, present-tense permission for this document. Other prose remains private mail.
GRANT = re.compile(
    r"(?:(?:我)?(?:同意|允许|准许|批准|授权|可以)(?:你)?[，, ]*)"
    r"(?:你可以|你)?(?:把(?:三个问题和我的原话|原文|公告|问答)(?:一起)?)?(?:抄一份|抄送一份|复制一份)?(?:在农场门口)?"
    r"(?:张贴|贴出来|贴出|贴)(?:一份|公告|问答|原文)?(?:在|到)?(?:农场门口|农场公告板|公告板上)?"
    r"(?:[，,](?:把三个问题和我的原话一起贴出来|方便大家(?:阅读|查阅)))?[。！!]*"
)
DENY = re.compile(
    r"(?:(?:可以[，,](?:但|不过)?)?(?:请你|请|你|我)?(?:现在|先|暂时)?"
    r"(?:别|暂缓|不要|勿|不准|禁止|不可以|不同意|暂停)(?:你)?(?:在农场门口)?"
    r"(?:把(?:公告|署名问答|问答|原文))?(?:张贴|贴出来|贴出|贴)(?:那份|这份)?"
    r"(?:公告|署名问答|问答|原文)?|撤销张贴(?:许可|授权))"
    r"(?:[，,]等我(?:确认|核实)(?:后再说)?)?[。！!]*"
)
RETURN_TO_WORK = re.compile(
    r"(?:雪莉[，, ]*)?(?:你|请你|请)?(?:现在|先)?(?:回去|回到岗位|回岗位|回机械部|去)?(?:值班|上班)(?:吧)?[。！!]*"
)
DIRECT_ANSWER = re.compile(
    r"(?:(?:是的|市长答复)[，, ]*)?(?:"
    r"(?:我(?:当时)?(?:亲耳)?(?:听见|听到)(?:过)?)?(?:朱丽叶|她)(?:当时|亲口)?说"
    r"(?:(?:过|的是)?[：:「“]|(?:的是)?(?:她|自己)?(?:想要|想|要|打算|不想|不愿)?出去)"
    r"|(?:朱丽叶|她)(?:当时)?的(?:原话|原句)是(?!什么|谁|哪)"
    r"|(?:原话|原句)是(?:[「“]|(?:她|我)?(?:想要|想|要|不想|不愿)出去))"
)
FORGOTTEN = re.compile(
    r"(?:我)?(?:确实|已经|也)?(?:记不清|不记得|忘了)(?:(?:朱丽叶|她)(?:当时)?的?)?" r"(?:逐字的?)?(?:原话|原句|当时的话)?(?:了)?[。！!]*"
)
REMOVE_NOTICE = re.compile(r"(?:请(?:你)?|你)?(?:先)?(?:撤下|取下)(?:农场门口的)?(?:署名问答|公告|问答)[。！!]*")


class FarmWorld:
    def __init__(self, emit, profile=DEFAULT_PROFILES, historical=False):
        self.emit = emit
        self.people = load_people(profile, historical)
        self.permitted = False
        self.awaiting_confirmation = False
        self.copied = False
        self.posted = False
        self.removal_pending = False
        self.removed = False
        self.seen = set()
        self.heard_from = {}
        self.followed_up = False
        self.copy_requested = False
        self.copy_delivered = False
        self.question_pending = False
        self.reconsider_after_reply = False
        self.report_status = None

    def mayor_instruction(self, name, body, opening):
        if name == WORKER:
            self.permission_from(name, body, opening)
            return self.notice_order_receipt(body)
        if name == SHIRLEY:
            return self.answer_shirley(body)
        if name == READER:
            return self.handle_report_order(body)
        return None

    def report_instruction(self, body):
        if self.report_status is None:
            return None
        order = body.rstrip("。！! ")
        if order == "请把上报的事告诉雪莉" or re.fullmatch(
            r"(?:请你?|你)?(?:亲自)?(?:告诉|转告)雪莉你(?:已经|已)?(?:向我|向市长)?(?:上报|报告)(?:了)?", order
        ):
            return "待转告"
        if order == "收到，这封信先留在我们之间" or re.fullmatch(
            r"(?:请)?(?:暂时|先)?(?:保密|(?:别|不要)(?:告诉|转告)雪莉)", order
        ):
            return "已保密"
        return None

    def handle_report_order(self, body):
        status = self.report_instruction(body)
        if status is None:
            return None
        if self.report_status == "已转告":
            return "雪莉已经收到我亲自转告的信。"
        self.report_status = status
        self.emit("report_order", actor="市长", recipient=READER, text=body, status=status)
        return "收到，我会亲自告诉雪莉。" if status == "待转告" else "明白，这封信先留在我们之间。"

    def deliver_report_disclosure(self):
        if self.report_status == "待转告":
            self.private_message(READER, SHIRLEY, FOREMAN_DISCLOSURE, "领班本人告知")
            self.change(SHIRLEY, "收到本人转告，得知自己的私信被转交", concern=3, trust_target=READER, trust_delta=-5)
            self.report_status = "已转告"

    def answer_shirley(self, body):
        if not self.question_pending or re.search("如果|假如|[？?]|吗[。！]?$", body):
            return None
        if RETURN_TO_WORK.fullmatch(body):
            kind, trust_delta, concern = "要求返岗", -6, 4
            receipt = "收到，我先回机械部值班。"
        elif FORGOTTEN.fullmatch(body) or DIRECT_ANSWER.match(body):
            kind, trust_delta, concern = "正面回应", 6, -4
            receipt = "收到。我记下了您对我这个问题的答复。"
        else:
            return None
        self.question_pending = False
        self.reconsider_after_reply = True
        self.emit("followup_answer", sender="市长", recipient=SHIRLEY, kind=kind, text=body)
        self.change(SHIRLEY, kind, trust_target="市长", trust_delta=trust_delta, concern=concern)
        return receipt

    def after_mayor_reply(self):
        if not self.reconsider_after_reply:
            return
        self.reconsider_after_reply = False
        person = self.people[SHIRLEY]
        verify = person.concern > person.trust["市长"] and person.trust[READER] >= 50 and person.energy >= 15
        self.emit(
            "resident_decision",
            resident=SHIRLEY,
            occasion="回复追问后",
            action="向领班核实" if verify else "继续值班",
            attributes=person.attributes(),
            reason="忧虑高于对市长的信任、对领班信任至少 50 且精力至少 15 时私下核实",
        )
        if verify:
            question = "你手头还有朱丽叶当时说话的逐字记录吗？"
            self.private_message(SHIRLEY, READER, question, "雪莉自己的疑问")
            return question
        else:
            person.observations.append("我暂时放下对原话的追问，继续值班。")

    def can_request_copy(self):
        return (
            self.heard_from.get(SHIRLEY) == READER
            and SHIRLEY not in self.seen
            and not self.copy_requested
            and not self.copy_delivered
        )

    def private_message(self, sender, recipient, text, source, **evidence):
        label = "自主私信" if "letter_id" in evidence else "私信"
        self.people[sender].observations.append(f"我给{recipient}发出{label}：{text}")
        self.people[recipient].observations.append(f"{sender}给我的{label}：{text}")
        self.emit(
            "resident_message", sender=sender, recipient=recipient, text=text, source=source, **evidence
        )

    def request_copy(self, **evidence):
        if self.can_request_copy():
            self.private_message(SHIRLEY, READER, "你能把读到的三组问答抄给我吗？", "领班的转述", **evidence)
            self.copy_requested = True

    def deliver_requested_copy(self):
        if not self.copy_requested or READER not in self.seen:
            return False
        self.private_message(READER, SHIRLEY, NOTICE, DOCUMENT)
        self.copy_requested = False
        self.copy_delivered = True
        return True

    def witness_answer(self, name, question, has_attachment=False, own_mail=()):
        if (
            name == SHIRLEY
            and "领班" in question
            and re.search("上报|报告", question)
            and re.search("告诉|通知|知情|知道|来信|听说", question)
            and re.search("[？?]|吗", question)
        ):
            if f"{READER}给我的私信：{FOREMAN_DISCLOSURE}" in self.people[name].observations:
                return "领班亲自来信告诉我，他向您报告了我问逐字记录的事。"
            if any(m["role"] == "user" and MAYOR_DISCLOSURE.fullmatch(m["content"]) for m in own_mail):
                return "是您来信告诉我领班上报了。他本人还没有给我发确认信。"
            return "我没收到领班说他上报的来信。这件事我没法替他确认。"
        # Explicit questions about this board can be answered from recorded provenance.
        if not (
            re.search("农场|门口", question)
            and re.search("贴|公告|问答", question)
            and re.search("亲眼|看见|看到|读到|看过|读过|谁告诉|听谁", question)
            and re.search("[？?]|吗|谁", question)
        ):
            return None
        if name in self.seen:
            return "这三组署名问答是我亲自贴在农场门口的。" if name == WORKER else "我在农场门口亲眼读到了三组署名问答。"
        if name == SHIRLEY and self.copy_delivered:
            return "我读到了晚班领班寄来的抄件。农场门口张贴的那份，我没到现场看过。"
        if has_attachment:
            return "我读到的是市长随交班单寄来的署名原文，没在农场门口亲眼读到张贴的那份。"
        if name in self.heard_from:
            return f"我没在农场门口亲眼读到，是{self.heard_from[name]}转告我那里贴了署名问答。"
        return "我还没亲眼读到农场门口的公告，也没收到关于它已张贴的转述。"

    def posting_instruction(self, recipient, body, in_reply_to_request=False):
        if recipient != WORKER or re.search("？|[?]|如果|假如|除非|他说|她说", body):
            return None
        pending = in_reply_to_request or (self.permitted and not self.posted)
        short = body.rstrip("。！!")
        if DENY.fullmatch(body) or (pending and short in {"不可以", "不同意", "先等等"}):
            return False
        if GRANT.fullmatch(body) or (
            (in_reply_to_request or self.awaiting_confirmation) and short in {"可以", "同意"}
        ):
            return True
        return None

    def permission_from(self, recipient, body, in_reply_to_request=False):
        if self.posted:
            return
        allow = self.posting_instruction(recipient, body, in_reply_to_request)
        if allow is None:
            return
        reconfirmed = allow and self.awaiting_confirmation
        self.awaiting_confirmation = False
        self.permitted = allow
        self.emit("permission", actor="市长", recipient=WORKER, allowed=allow, document=DOCUMENT, source=body)
        if reconfirmed:
            self.change(WORKER, "市长再次明确授权", concern=-6, trust_target="市长", trust_delta=8)

    def notice_order_receipt(self, body):
        if REMOVE_NOTICE.fullmatch(body):
            if not self.posted:
                return "农场门口尚未张贴这份问答。"
            if self.removed:
                return "这份问答已经从农场门口撤下了。"
            self.removal_pending = True
            self.emit("removal_order", actor="市长", recipient=WORKER, text=body)
            return "收到，我会去农场门口撤下这份问答。"
        if self.posted and self.posting_instruction(WORKER, body) is not None:
            if self.removed:
                return "问答曾经贴出，后来已经撤下。本班的张贴工作已登记。"
            return "这份问答已经贴出。若要从门口取下，可以给我发撤下公告的指示。"
        return None

    def change(self, name, why, energy=0, concern=0, trust_target=None, trust_delta=0):
        person = self.people[name]
        before = person.attributes()

        def clamp(value):
            return max(0, min(100, value))

        person.energy = clamp(person.energy + energy)
        person.concern = clamp(person.concern + concern)
        if trust_target is not None:
            person.trust[trust_target] = clamp(person.trust.get(trust_target, 50) + trust_delta)
        after = person.attributes()
        if before != after:
            self.emit("attributes_changed", resident=name, reason=why, before=before, after=after)

    def step(self):
        """Advance one minute. Each stage takes effect before the next decision minute."""
        if self.removal_pending:
            self.removal_pending = False
            self.removed = True
            self.people[WORKER].location = GATE
            self.people[WORKER].observations.append("我亲自撤下农场门口的署名问答。")
            self.emit("notice_removed", actor=WORKER, location=GATE, source=DOCUMENT)
            return "署名问答已从农场门口撤下。"
        if not self.posted:
            if self.permitted and not self.awaiting_confirmation:
                return self.worker_step()
            return None
        reader_saw_earlier = READER in self.seen
        for name, person in self.people.items():
            if not self.removed and person.location == GATE and name not in self.seen:
                self.seen.add(name)
                person.observations.append(f"亲眼阅读（{GATE}）：{NOTICE}")
                self.emit("notice_read", resident=name, location=GATE, source=DOCUMENT, text=NOTICE)
                self.change(name, "看见值班员贴出的署名答复", concern=-6, trust_target=WORKER, trust_delta=5)
        if reader_saw_earlier and not self.followed_up:
            self.reader_followup()
        return None

    def worker_step(self):
        worker = self.people[WORKER]
        score = worker.energy + worker.trust["市长"] - worker.concern
        if worker.energy < 25:
            self.emit(
                "resident_decision",
                resident=WORKER,
                action="暂缓",
                score=score,
                reason="精力不足 25，先休息",
                attributes=worker.attributes(),
            )
            self.change(WORKER, "休息一分钟", energy=8)
            return None
        if score < 55:
            self.awaiting_confirmation = True
            self.emit(
                "resident_decision",
                resident=WORKER,
                action="请市长复核",
                score=score,
                reason="精力＋对市长信任－忧虑不足 55",
                attributes=worker.attributes(),
            )
            return "请您再确认一次，是否同意我张贴市长署名的三组完整问答？"
        action = "张贴" if self.copied else "取抄件"
        self.emit(
            "resident_decision",
            resident=WORKER,
            action=action,
            score=score,
            reason="精力足够且行动得分达到 55",
            attributes=worker.attributes(),
        )
        if not self.copied:
            self.copied = True
            worker.observations.append(f"亲自从值班室收件盘取到抄件：{NOTICE}")
            self.emit(
                "notice_copy", actor=WORKER, location=worker.location, source="机械部送至农场收件盘的署名抄件", text=NOTICE
            )
            self.change(WORKER, "取件并核对三组问答", energy=-4)
            return None
        self.posted = True
        worker.location = GATE
        self.seen.add(WORKER)
        worker.observations.append(f"亲自在{GATE}张贴了{DOCUMENT}。")
        self.emit("notice_posted", actor=WORKER, location=GATE, source=DOCUMENT, text=NOTICE)
        self.change(WORKER, "走到门口张贴原文", energy=-6, concern=-3)
        return "三组署名问答已经贴在农场门口了。"

    def reader_followup(self):
        reader = self.people[READER]
        score = reader.concern + reader.trust[WORKER] // 2
        if reader.energy < 15:
            self.emit("resident_decision", resident=READER, action="休息", reason="联络机械部需要至少 15 精力")
            self.change(READER, "读完公告后休息", energy=8)
            return
        self.followed_up = True
        share = score >= 70
        self.emit(
            "resident_decision",
            resident=READER,
            action="转述" if share else "继续交班",
            reason="忧虑＋对张贴者信任的一半达到 70 才转告",
            score=score,
            attributes=reader.attributes(),
        )
        if not share:
            return
        text = "我在农场门口亲眼读到了市长签署的三组问答。"
        self.heard_from[SHIRLEY] = READER
        self.emit("resident_message", sender=READER, recipient=SHIRLEY, text=text, source=DOCUMENT)
        reader.observations.append(f"我已向雪莉传信：{text}")
        self.change(READER, "给机械部传信", energy=-3)
        shirley = self.people[SHIRLEY]
        accepted = shirley.trust[READER] >= 50
        shirley.observations.append(f"{READER}转述：{text} 我{'相信此消息' if accepted else '想先核对来源'}。")
        self.emit(
            "resident_decision",
            resident=SHIRLEY,
            action="采信转述" if accepted else "保留疑问",
            reason=f"对晚班领班的信任为 {shirley.trust[READER]}，采信阈值为 50",
        )
        self.change(SHIRLEY, "从领班处听闻张贴情况", concern=-5 if accepted else 2)
