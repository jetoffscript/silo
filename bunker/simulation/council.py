"""三层分别表态，全部收齐后才公布议事结果。"""
from dataclasses import dataclass, field

from bunker.simulation.dispatch import DEPARTMENT
from bunker.simulation.world import ARCHIVIST

WITH_REPORT = "议事：附检修结单"
INVITE_ONLY = "议事：仅发邀请"
HEARINGS = {f"协调：{department}": name for name, department in DEPARTMENT.items()}
PILOT = "联合值班先试行一班，到点各部门可恢复原班。参加的代表分别签署。"
BALLOTS = ("同意联班", "要求协调", "维持分班")


@dataclass
class Council:
    order: str = ""
    votes: dict = field(default_factory=dict)

    petitioner: str = ""
    proposal: str = ""
    pilot_signers: list = field(default_factory=list)

    def orders(self, dispatch):
        if not dispatch.closed:
            return []
        if not self.order:
            return [WITH_REPORT, INVITE_ONLY]
        if self.petitioner:
            return []
        return [order for order, name in HEARINGS.items() if self.votes.get(name) == "要求协调"]

    def invite(self, game, order):
        if order in HEARINGS:
            self.petitioner = HEARINGS[order]
            self.proposal = "待提案"
            game.deliver_mayor_letter(
                self.petitioner,
                "市长受理本次协调。你可以提出只试行一班的修订案，由其他部门自行决定是否参加。" "随函附检修签收簿：" + game.dispatch.closing_text(),
            )
            return
        self.order = order
        invitation = "下一班是否恢复三层联合值班？请各部门独立表态。三方收齐后，办公室将把具名纪要发给三层代表。"
        if order == WITH_REPORT:
            invitation += "\n附件：" + game.dispatch.closing_text()
        for name in DEPARTMENT:
            game.deliver_mayor_letter(name, invitation)

    def step(self, game):
        if self.proposal == "待提案":
            self.hear(game)
            return
        if self.proposal == "待联署":
            self.collect(game)
            return
        if not self.order or self.votes:
            return
        decisions = []
        for name in DEPARTMENT:
            vote, _, seq = game.civic_decision(
                name,
                "三层议事",
                "市长来信征询下一班是否联班。请代表自己的部门表态。" "同意联班将签署共同值班意向，要求协调将申请单独商谈，维持分班将保留当前安排。",
                list(BALLOTS),
                "维持分班",
            )
            self.votes[name] = vote
            decisions.append(seq)
        statements = "，".join(DEPARTMENT[name] + vote for name, vote in self.votes.items())
        if all(v == "同意联班" for v in self.votes.values()):
            result = "三层同意联班，下一班的联合值班意向书已签齐。"
        elif "要求协调" in self.votes.values():
            result = "办公室收到协调申请。下一班暂按分班排班，等待协商。"
        else:
            result = "联班意向书未签齐。下一班维持分班。"
        text = "三层议事纪要：" + statements + "。" + result
        for name in DEPARTMENT:
            game.world.people[name].observations.append(text)
            game.emit("registry_entry", recipient=name, text=text)
        game.emit("council_closed", votes=self.votes.copy(), text=text)
        game.report_to_mayor(ARCHIVIST, text, source="具名议事纪要", decision_seqs=decisions)

    def hear(self, game):
        name = self.petitioner
        action, _, seq = game.civic_decision(
            name,
            "起草联班修订案",
            "你的协调申请得到一次提案席位。" "提出一班试行表示本部门愿意签署，并逐一征询其他两层。" + PILOT,
            ["提出一班试行", "维持原意见"],
            "维持原意见",
        )
        if action == "维持原意见":
            self.proposal = "已撤回"
            game.report_to_mayor(name, "我维持原意见，这次不向其他部门提出修订案。", source="协调席回执", decision_seq=seq)
            return
        self.proposal = "待联署"
        self.pilot_signers.append(name)
        text = f"{DEPARTMENT[name]}提议：{PILOT}"
        game.report_to_mayor(name, text, source="协调席回执", decision_seq=seq)
        for peer in DEPARTMENT:
            if peer != name:
                game.world.private_message(name, peer, text, "联班修订案", decision_seq=seq)

    def collect(self, game):
        decisions = []
        for peer in DEPARTMENT:
            if peer == self.petitioner:
                continue
            action, _, seq = game.civic_decision(
                peer, "审阅同事的修订案", "你的同事提出修订案。" + PILOT, ["同意试行", "维持分班"], "维持分班"
            )
            decisions.append(seq)
            if action == "同意试行":
                self.pilot_signers.append(peer)
        self.proposal = "已结案"
        participants = "、".join(DEPARTMENT[n] for n in self.pilot_signers)
        if len(self.pilot_signers) < 2:
            text = f"只有{participants}签署修订案，下一班仍分别值班。"
        else:
            text = participants + "试行一班。"
            others = [dept for n, dept in DEPARTMENT.items() if n not in self.pilot_signers]
            if others:
                text += "、".join(others) + "维持分班。"
        text = "协调席结案：" + text
        for name in DEPARTMENT:
            game.world.people[name].observations.append(text)
            game.emit("registry_entry", recipient=name, text=text)
        game.emit("pilot_closed", petitioner=self.petitioner, signers=self.pilot_signers.copy(), text=text)
        game.report_to_mayor(ARCHIVIST, text, source="试行班签署记录", decision_seqs=decisions)
