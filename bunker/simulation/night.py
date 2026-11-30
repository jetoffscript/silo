"""首班之后的交接、个人待办和夜班点名。时钟从第一天 13:05 起算。"""
from dataclasses import dataclass, field

from bunker.simulation.term import ATTEND, ONE, names
from bunker.simulation.world import ARCHIVIST, ROSTER

ORIGINAL, REST = "返回原岗", "休息未到岗"
UNCONFIRMED = "暂未签到"
QUIET, LATER, REPORT = "暂不联系", "夜里再核实", "写信请市长核实"
REPLY, SILENT = "按手头记录回复", "暂不答复"
DESK = "中层联班交接台"


def record_presence(game, name, action, seq, occasion, event):
    person = game.world.people[name]
    location = {ATTEND: DESK, ORIGINAL: ROSTER[name]["地点"], REST: "休息区"}.get(action)
    if location is not None:
        person.location = location
        person.observations.append(f"{occasion}时我选择了「{action}」，人在{location}。")
        game.world.change(name, "夜班点名" if event == "night_attendance" else occasion, energy=4 if action == REST else -3)
    else:
        person.observations.append(f"{occasion}时没有确认我的去处。")
    game.emit(event, resident=name, action=action, location=location, decision_seq=seq)


def roll_text(shift, attendance):
    return shift + "点名册。" + "".join(
        f"{label}：{names(n for n, v in attendance.items() if v == action)}。"
        for action, label in ((ATTEND, "到联班交接台"), (ORIGINAL, "到原岗"), (REST, "休息未到岗"), (UNCONFIRMED, "未签到"))
    )


def attendance_action(name, text):
    # A complete, unambiguous destination on this person's roll also identifies the action.
    return {ROSTER[name]["地点"]: ORIGINAL, "回到原岗位": ORIGINAL, DESK: ATTEND, "休息区": REST}.get(text, text)


def next_preparation(minute):
    # Find the next 19:45 strictly after the first roll call.
    first_evening = (19 * 60 + 45) - (13 * 60 + 5)
    return minute + 1 + (first_evening - minute - 1) % 1440


def order_text(term):
    return "只试行一班，到点可恢复原班" if term.command == ONE else "连续联班三班，第三班结束后可恢复原班"


@dataclass
class Night:
    prepare_at: int = -1
    waiting: dict = field(default_factory=dict)  # requester -> actual recipient, until next minute
    revisit: list = field(default_factory=list)
    sources: dict = field(default_factory=dict)  # original agreement learned in a night reply
    attendance: dict = field(default_factory=dict)
    done: bool = False

    def milestones(self):
        return (self.prepare_at + 15, self.prepare_at + 615)  # 20:00, 06:00

    def consider(self, game, residents, occasion):
        deliveries = []
        for name in residents:
            person = game.world.people[name]
            term = game.term
            contacts = [n for n in game.world.people if n != name and
                        (n in person.trust or (n in term.crew and ROSTER[n]["部门"] == ROSTER[name]["部门"]))]
            targets = {"私询" + n: n for n in contacts}
            options = [*targets, REPORT, QUIET]
            if occasion == "交班前打算":
                options.append(LATER)
            task = (f"你是{ROSTER[name]['岗位']}。你本人收到的排班单写着「{order_text(term)}」，"
                    f"你选择了「{term.choices[name]}」。"
                    "根据自己的通信、精力和工作侧重，决定是否需要找人核实下一班。")
            action, _, seq = game.civic_decision(name, occasion, task, options, QUIET)
            if action in targets:
                deliveries.append((name, targets[action], seq))
            elif action == LATER:
                self.revisit.append(name)
                person.observations.append("我打算午夜再核对排班期限。")
            elif action == REPORT:
                game.report_to_mayor(name, f"我收到的排班单写着「{order_text(term)}」，请您核实这次联班的期限。",
                                     source="夜班核实", decision_seq=seq)
        for sender, target, seq in deliveries:
            text = f"我的排班单写着「{order_text(game.term)}」。你手头有能核对期限的记录吗？"
            game.world.private_message(sender, target, text, "夜班核实", decision_seq=seq)
            self.waiting[sender] = target

    def reply_text(self, game, name, sender, chain):
        if name in game.term.crew:
            record = f"我自己的排班单写着「{order_text(game.term)}」。"
        else:
            record = "我手头没有本次联班排班单。"
        if chain:
            witness = "我参加协调时记下" if len(chain) == 1 else f"{chain[-2]}曾私下告诉我"
            record += f"{witness}的原约定是试行一班。"
        return record

    def quoted_answer(self, name):
        return None

    def receive_reply(self, game, name, sender, record, chain, seq, quoted=None):
        game.world.private_message(name, sender, record, "夜班答复", decision_seq=seq)
        if chain and sender not in chain and sender not in game.term.sources:
            self.sources.setdefault(sender, [*chain, sender])

    def answer(self, game, *, retry_at_midnight=True):
        replies = []
        pending = {}
        for sender, name in self.waiting.items():
            if game.pump.occupied(name):
                pending[sender] = name
                continue
            chain = game.term.sources.get(name) or self.sources.get(name)
            record = self.reply_text(game, name, sender, chain)
            task = f"{sender}私下来信核实期限。你能答复的本人记录是「{record}」。你也可以先不回。"
            action, _, seq = game.civic_decision(name, f"夜班答复{sender}", task, [REPLY, SILENT], SILENT)
            if action == REPLY:
                replies.append((name, sender, record, chain, seq, self.quoted_answer(name)))
            elif retry_at_midnight and sender not in self.revisit and game.minutes < self.prepare_at + 255:
                # Only the lack of a receipt is observable to the sender.
                self.revisit.append(sender)
        for reply in replies:
            self.receive_reply(game, *reply)
        self.waiting = pending

    def attendance_evidence(self, game, name):
        return ""

    def roll_call(self, game):
        options = [ATTEND, ORIGINAL, REST, UNCONFIRMED]
        for name in game.term.crew:
            task = (f"现在第二班点名。你收到的排班单写着「{order_text(game.term)}」。"
                    f"你的原岗在{ROSTER[name]['地点']}。你也可以自行去交接台候班。结合你的见闻与精力，选择实际去处。")
            task += self.attendance_evidence(game, name)
            action, _, seq = game.civic_decision(name, "第二班点名", task, options, UNCONFIRMED)
            self.attendance[name] = action
            record_presence(game, name, action, seq, "第二班点名", "night_attendance")
        # The signed roll is available to the registrar; private inquiries are not part of it.
        text = self.register_text()
        game.world.people[ARCHIVIST].observations.append(text)
        game.emit("registry_entry", recipient=ARCHIVIST, text=text)

    def register_text(self):
        return roll_text("第二班", self.attendance)

    def step(self, game):
        if not game.term.closed or self.done:
            return
        if self.prepare_at < 0:
            self.prepare_at = next_preparation(game.minutes)
        age = game.minutes - self.prepare_at
        if age == 0:
            self.consider(game, game.term.crew, "交班前打算")
        elif self.waiting:
            self.answer(game)
        elif age == 15:
            self.roll_call(game)
        elif age == 255 and self.revisit:
            residents, self.revisit = self.revisit, []
            self.consider(game, residents, "夜间复核")
        elif age == 615:
            game.report_to_mayor(ARCHIVIST, self.register_text(), source="夜班晨报")
            self.done = True
