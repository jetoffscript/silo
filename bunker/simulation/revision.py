"""三班排班单的正式处置，以及次晨换班。签发、个人收件和实际点名分别记账。"""
from dataclasses import dataclass, field

from bunker.simulation.night import ATTEND, ORIGINAL, REST, UNCONFIRMED, order_text, record_presence, roll_text
from bunker.simulation.night_reply import contacts, local_answer
from bunker.simulation.term import THREE, names
from bunker.simulation.world import ARCHIVIST, ROSTER

AMEND = "改签：签发一班更正单"
RETAIN = "改签：保留原三班"
ORDERS = (AMEND, RETAIN)
COPY = "市长签发的排班更正单：原三班单更正为只试行首班。已点名的班次照实留档，下一班恢复各自原岗。"
RETAINED = "原三班排班单继续有效，本次未另发文书。"


@dataclass
class Revision:
    decision: str = ""
    issued: int = -1
    delivered: list = field(default_factory=list)
    appointments: dict = field(default_factory=dict)
    waiting: dict = field(default_factory=dict)
    attendance: dict = field(default_factory=dict)

    def available_shift(self, game):
        return game.term.command == THREE and bool(game.night.attendance) and getattr(game.night, "routine_version", 1) == 2

    def roll_at(self, game):
        return game.night.milestones()[0] + 12 * 60

    def pending_shift(self, game):
        return self.available_shift(game) and not self.attendance and game.minutes < self.roll_at(game)

    def orders(self, game):
        if not self.decision and self.available_shift(game) and game.minutes < self.roll_at(game) - 15:
            return list(ORDERS)
        return []

    def issue(self, game, decision):
        self.decision, self.issued = decision, game.minutes
        game.emit("revision_registered", actor="市长", command=decision, duration=1 if decision == AMEND else 3,
                  text=COPY if decision == AMEND else RETAINED)

    def document(self, game, name):
        if name in self.delivered:
            return COPY
        if name in game.term.crew:
            return f"我手里的市长排班单写着「{order_text(game.term)}」。"
        return "我没收到这次联班的书面排班单。"

    def deliver(self, game):
        for name in game.term.crew:
            game.deliver_mayor_letter(name, COPY, kind="revision_copy")
            self.delivered.append(name)
        game.report_to_mayor(ARCHIVIST, "更正单投递登记。已送到个人信箱：" + names(self.delivered) + "。",
                             source="更正单投递登记")

    def check_in(self, game, residents):
        letters = []
        for name in residents:
            del self.appointments[name]
            peers = contacts(game, name)
            targets = {"私询" + peer: peer for peer in peers}
            options = ["向市长核实", *targets, "照手头材料交班"]
            person = game.world.people[name]
            known = self.document(game, name) + local_answer(game, name)
            task = (f"你是{ROSTER[name]['岗位']}，临近第三班点名。{known} 结合刚收到的消息和自己的回签，"
                    "材料够用可以直接交班，也可以查问一次。联系人及信任：" +
                    "、".join(f"{n} {person.trust.get(n,50)}" for n in peers))
            action, _, seq = game.civic_decision(name, "第三班前核实", task, options, options[-1])
            text = known + "请核对我第三班的交接去处。"
            if action in targets:
                letters.append((name, targets[action], text, seq))
            elif action == "向市长核实":
                game.report_to_mayor(name, text, source="第三班前询问", decision_seq=seq)
        for sender, recipient, text, seq in letters:
            game.world.private_message(sender, recipient, text, "第三班前询问", decision_seq=seq)
            self.waiting[sender] = recipient

    def answer(self, game):
        replies = []
        for sender, name in self.waiting.items():
            record = self.document(game, name) + local_answer(game, name)
            task = f"{sender}来信核实第三班，你自己能提供的记录是「{record}」。是否回信？"
            action, _, seq = game.civic_decision(name, f"第三班答复{sender}", task, ["回信", "暂不回复"], "暂不回复")
            if action == "回信":
                replies.append((name, sender, record, seq))
        self.waiting.clear()
        for name, sender, text, seq in replies:
            game.world.private_message(name, sender, text, "第三班核实答复", decision_seq=seq)

    def roll_call(self, game):
        decisions = []
        for name in game.term.crew:
            task = (f"第三班开始。你是{ROSTER[name]['岗位']}，原岗在{ROSTER[name]['地点']}。"
                    f"{self.document(game,name)}{local_answer(game,name)}"
                    f"第二班你实际选择了「{game.night.attendance[name]}」。请根据现有材料和精力选择实际去处。")
            action, _, seq = game.civic_decision(name, "第三班点名", task, [ATTEND, ORIGINAL, REST, UNCONFIRMED], UNCONFIRMED)
            self.attendance[name] = action
            record_presence(game, name, action, seq, "第三班点名", "third_attendance")
            decisions.append(seq)
        game.term.register(game, "第三班点名册", roll_text("第三班", self.attendance), decisions)

    def step(self, game):
        if not self.available_shift(game) or self.attendance:
            return
        roll = self.roll_at(game)
        if self.decision == AMEND and game.minutes == self.issued + 1:
            self.deliver(game)
        if game.minutes == roll - 15:
            for name in game.term.crew:
                _, delay = game.night.work(game, name)
                self.appointments[name] = game.minutes + delay
        if self.waiting:
            self.answer(game)
        due = [n for n, t in self.appointments.items() if t == game.minutes]
        if due:
            self.check_in(game, due)
        if game.minutes == roll:
            self.roll_call(game)
