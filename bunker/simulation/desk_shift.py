"""第三班的具名交接单。点名、签领和首笔工作各有独立的记录。"""
from dataclasses import dataclass, field

from bunker.simulation.night import ATTEND, DESK, ORIGINAL
from bunker.simulation.night_reply import local_answer
from bunker.simulation.term import names
from bunker.simulation.world import ROSTER

LEAVE, STAY, HOLD = "交单后回原岗", "交单后留下接班", "暂缓交单"
GO, JOIN, WAIT = "返回原岗", "留下接班", "暂候"
SELF, START, DEFER = "续办自己的班", "登记首笔工作", "暂缓开工"
HOME = "原岗"


def handover_action(text):
    # “留接班”是“留下接班”的省略说法，两者都包括先交出自己的单。
    return STAY if text == "交单后留接班" else text


@dataclass
class DeskShift:
    phase: int = 0
    intents: dict = field(default_factory=dict)
    claims: dict = field(default_factory=dict)  # 交单人 -> 签领人
    routes: dict = field(default_factory=dict)  # 工作候选人 -> 原岗或交单人
    working: dict = field(default_factory=dict)  # 已写下首笔工作的人

    def remaining(self, game):
        return 3 - self.phase if game.revision.attendance else 0

    def posted(self):
        return [n for n, action in self.intents.items() if action in (LEAVE, STAY)]

    def decide(self, game, name, occasion, task, options, fallback):
        papers = game.revision.document(game, name) + local_answer(game, name)
        return game.civic_decision(name, occasion,
            f"你的原岗是{ROSTER[name]['地点']}的{ROSTER[name]['岗位']}。{papers} {task}", options, fallback)

    def return_home(self, game, name, seq):
        self.routes[name] = HOME
        person = game.world.people[name]
        person.location = ROSTER[name]["地点"]
        person.observations.append(f"交接后我已返回{person.location}。")
        game.emit("desk_return", resident=name, location=person.location, action=GO, decision_seq=seq)

    def collect(self, game):
        for name in game.term.crew:
            place = game.revision.attendance[name]
            if place == ORIGINAL:
                self.routes[name] = HOME
            if game.receipt_followup and game.receipt.busy(name):
                continue
            if place != ATTEND or game.world.people[name].location != DESK:
                continue
            has_slip = game.night.attendance[name] == ATTEND
            task = ("你到交接台了。你带着第二班自己名下的联班交接单。交单后可以回原岗值班，也可以留下签领第三班的工作；"
                    "若未准备好交单，可以暂缓。" if has_slip else
                    "你到交接台了，手里没有上一班的交接单。可以回原岗、留下签领公开工单，或在这里等候。")
            opts = [LEAVE, STAY, HOLD] if has_slip else [GO, JOIN, WAIT]
            action, _, seq = self.decide(game, name, "交接去留", task, opts, opts[-1])
            self.intents[name] = action
            game.world.people[name].observations.append(f"我在第三班交接台选择了「{action}」。")
            game.emit("desk_intent", resident=name, action=action, posted=action in (LEAVE, STAY), decision_seq=seq)
            if action in (LEAVE, GO):
                self.return_home(game, name, seq)

    def assign(self, game):
        posted = self.posted()
        decisions = []
        # 按点名顺序在同一本交接簿上签领，每一次签领立即占用该单。
        for name in game.term.crew:
            if game.receipt_followup and game.receipt.busy(name):
                continue
            if self.intents.get(name) not in (STAY, JOIN) or game.world.people[name].location != DESK:
                continue
            available = {SELF if n == name else f"接{n}的班": n for n in posted if n not in self.claims}
            task = ("你刚选择留下来接班。联班工作是在交接台核对一份交接单并续写记录。"
                    f"目前仍待领的单属于：{names(available.values())}。可以签领其中一份，回原岗或暂候。")
            action, _, seq = self.decide(game, name, "交接签领", task, [*available, GO, WAIT], WAIT)
            decisions.append(seq)
            if action in available:
                owner = available[action]
                self.claims[owner] = name
                self.routes[name] = owner
                game.emit("desk_claim", resident=name, owner=owner, action=action, decision_seq=seq)
            elif action == GO:
                self.return_home(game, name, seq)
            game.world.people[name].observations.append(f"我在交接簿前选择了「{action}」。")
        pairs = [f"{a}自续" if a == b else f"{b}接{a}的班" for a, b in self.claims.items()]
        missing = [n for n,v in game.night.attendance.items() if v == ATTEND and n not in posted]
        text = ("第三班交接簿。签领：" + names(pairs) + "。已交单待领：" +
                names(n for n in posted if n not in self.claims) + "。上一班未交单：" + names(missing) + "。")
        game.term.register(game, "第三班交接簿", text, decisions)

    def record_work(self, game):
        decisions = []
        for name in game.term.crew:
            if game.receipt_followup and game.receipt.busy(name):
                continue
            if name not in self.routes:
                continue
            owner = self.routes[name]
            location = ROSTER[name]["地点"] if owner == HOME else DESK
            if game.world.people[name].location != location:
                continue
            work = (f"填写{location}第三班首条岗位值班记录" if owner == HOME else
                    f"核对{owner}交来的联班单，写下第三班首条交接记录")
            task = f"你已在{location}。眼前的工作是「{work}」。现在就办并署名登记，还是暂缓开工？"
            action, _, seq = self.decide(game, name, "第三班开工", task, [START, DEFER], DEFER)
            decisions.append(seq)
            if action == START:
                self.working[name] = owner
                game.world.people[name].observations.append(f"我已在{location}{work}。")
                game.world.change(name, "第三班开工", energy=-1)
                game.emit("work_entry", resident=name, assignment=owner, location=location, action=work, decision_seq=seq)
        joint = [f"{n}（{a}的单）" for n,a in self.working.items() if a != HOME]
        home = [f"{ROSTER[n]['地点']}·{n}" for n,a in self.working.items() if a == HOME]
        text = ("第三班首笔工作登记。交接台：" + names(joint) + "。原岗：" + names(home) +
                "。本轮没有首笔记录：" + names(n for n in game.term.crew if n not in self.working) + "。")
        game.term.register(game, "第三班开工回执", text, decisions)

    def step(self, game):
        if self.remaining(game) and game.minutes > game.revision.roll_at(game):
            (self.collect, self.assign, self.record_work)[self.phase](game)
            self.phase += 1
