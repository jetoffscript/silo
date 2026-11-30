"""试行班排班。传阅原约定、个人回签、实际点名分别结算。"""
from dataclasses import dataclass, field

from bunker.simulation.council import PILOT
from bunker.simulation.world import ARCHIVIST, ROSTER, SHIRLEY

ONE = "排班：按原约定试行一班"
THREE = "排班：延长至连续三班"
DURATIONS = {ONE: 1, THREE: 3}
SIGN, REVIEW, HOLD = "签署排班单", "向市长提出期限异议", "暂缓回签"
ATTEND, STAY = "到联班岗位", "留在原岗"


def names(group):
    return "、".join(group) or "无人"


def crew_for(council):
    departments = {ROSTER[name]["部门"] for name in council.pilot_signers}
    return [n for n, r in ROSTER.items() if r["部门"] in departments and r["联班轮值"]]


@dataclass
class Term:
    command: str = ""
    start: int = -1
    crew: list = field(default_factory=list)
    # How each informed resident received the original one-shift agreement.
    sources: dict = field(default_factory=dict)
    requests: dict = field(default_factory=dict)
    choices: dict = field(default_factory=dict)
    arrived: list = field(default_factory=list)
    closed: bool = False

    @property
    def signed(self):
        return [n for n in self.crew if self.choices.get(n) == SIGN]

    def orders(self, council):
        if (
            not self.command
            and council.proposal == "已结案"
            and SHIRLEY in council.pilot_signers
            and len(council.pilot_signers) >= 2
        ):
            return list(DURATIONS)
        return []

    def issue(self, game, command):
        self.command, self.start = command, game.minutes
        self.crew = crew_for(game.council)
        self.sources = {n: [n] for n in game.council.pilot_signers}
        duration = "只试行一班，到点可恢复原班" if DURATIONS[command] == 1 else "连续联班三班，第三班结束后可恢复原班"
        letter = f"排班单：本次{duration}。请各人回签，首班于{game.clock(4)}点名。"
        for name in self.crew:
            game.deliver_mayor_letter(name, letter)
        game.emit("term_issued", actor="市长", crew=list(self.crew), text=letter)

    def pass_word(self, game, senders):
        # Take all decisions before delivery. A recipient cannot relay within the same round.
        deliveries = []
        for sender in senders:
            colleagues = [
                n
                for n in self.crew
                if n not in self.sources[sender] and ROSTER[n]["部门"] == ROSTER[sender]["部门"]
            ]
            if not colleagues:
                continue
            trust = game.world.people[sender].trust
            options = {f"私下转告{n}": n for n in colleagues}
            task = (
                "你掌握的原约定："
                + PILOT
                + " 来路："
                + " → ".join(self.sources[sender])
                + "。你可以将原约定转告一位同班人，也可不传。你对同班人的信任："
                + "、".join(f"{n} {trust.get(n, 50)}" for n in colleagues)
            )
            choice, _, seq = game.civic_decision(sender, "是否传话核对排班期限", task, [*options, "暂不传话"], "暂不传话")
            if choice in options:
                deliveries.append((sender, options[choice], seq))
        for sender, recipient, seq in deliveries:
            self.relay(game, sender, recipient, seq)

    def relay(self, game, sender, recipient, seq):
        chain = self.sources[sender]
        origin = "我参加了协调" if len(chain) == 1 else f"我听{chain[-2]}转述"
        text = f"{origin}，原约定是「{PILOT}」"
        game.world.private_message(
            sender, recipient, text, "排班期限转述", decision_seq=seq, chain=[*chain, recipient]
        )
        self.sources.setdefault(recipient, [*chain, recipient])

    def ask(self, game):
        for name in self.crew:
            if name in self.sources:
                continue
            dept = ROSTER[name]["部门"]
            colleagues = [n for n in self.crew if n != name and ROSTER[n]["部门"] == dept]
            options = {f"私下询问{n}": n for n in colleagues}
            contacts = "、".join(
                f"{n}（{ROSTER[n]['岗位']}，信任{game.world.people[name].trust.get(n,50)}）" for n in colleagues
            )
            task = f"你是{ROSTER[name]['岗位']}，已收到市长的排班单。回签前可以问同事协调时约定了多久，" f"也可以直接按现有材料处理。同班联系人：{contacts}。"
            choice, _, seq = game.civic_decision(name, "向谁核对排班期限", task, [*options, "不询问"], "不询问")
            if choice in options:
                recipient = options[choice]
                self.requests[name] = recipient
                game.world.private_message(
                    name, recipient, "回签前我想确认：协调时原来约定联班多久？", "排班期限询问", decision_seq=seq
                )

    def answer(self, game):
        for requester, recipient in self.requests.items():
            knows = recipient in self.sources
            reply = "答复原约定" if knows else "说明尚未核实"
            task = f"{requester}私信问你协调时约定联班多久。" + ("你有原约定的来源，可以如实回复。" if knows else "你没有收到原约定，可以说明尚未核实。")
            choice, _, seq = game.civic_decision(
                recipient, f"答复{requester}的排班询问", task, [reply, "暂不回信"], "暂不回信"
            )
            if choice == reply:
                if knows:
                    self.relay(game, recipient, requester, seq)
                else:
                    game.world.private_message(
                        recipient, requester, "我还没核实协调时约定的期限。", "排班期限答复", decision_seq=seq
                    )

    def register(self, game, source, text, decisions):
        game.world.people[ARCHIVIST].observations.append(text)
        game.emit("registry_entry", recipient=ARCHIVIST, text=text)
        game.report_to_mayor(ARCHIVIST, text, source=source, decision_seqs=decisions)

    def collect(self, game):
        decisions = []
        for name in self.crew:
            chain = self.sources.get(name, [])
            evidence = "请依据本人实际收到的通信判断。"
            if chain:
                origin = "你本人参加过协调" if len(chain) == 1 else f"{chain[-2]}私下告诉过你"
                evidence = f"{origin}，原约定是「{PILOT}」。"
                if len(chain) > 1:
                    trust = game.world.people[name].trust.get(chain[-2], 50)
                    evidence += f"你对这位来信人的信任为{trust}。"
            task = f"你是{ROSTER[name]['岗位']}。{evidence}请核对自己收到的排班期限。" "愿意接受便签署，认为期限需要更改可以向市长提出异议，拿不准可以暂缓。"
            action, _, seq = game.civic_decision(name, "排班回签", task, [SIGN, REVIEW, HOLD], HOLD)
            decisions.append(seq)
            self.choices[name] = action
            game.world.people[name].observations.append(f"我处理本次排班单时选择了「{action}」。")
            game.emit("term_signature", resident=name, action=action, decision_seq=seq)
            if action == REVIEW:
                text = "请复核这份排班单的期限，我暂不签署。"
                if chain:
                    source = "我参加协调时记下" if len(chain) == 1 else f"我听{chain[-2]}说"
                    text = f"{source}的原约定是试行一班。我对本次排班期限有异议，请复核。"
                game.report_to_mayor(name, text, source="排班期限异议", decision_seq=seq)
        self.register(
            game,
            "排班回签登记",
            "排班回签登记：已签："
            + names(self.signed)
            + "。提出期限异议："
            + names(n for n in self.crew if self.choices[n] == REVIEW)
            + "。暂缓："
            + names(n for n in self.crew if self.choices[n] == HOLD)
            + "。",
            decisions,
        )

    def roll_call(self, game):
        decisions = []
        for name in self.crew:
            task = f"现在是首班点名。你此前的回签决定是「{self.choices[name]}」。请决定此刻去哪里工作。"
            action, _, seq = game.civic_decision(name, "首班点名", task, [ATTEND, STAY], STAY)
            decisions.append(seq)
            if action == ATTEND:
                self.arrived.append(name)
                game.world.people[name].location = "中层联班交接台"
                game.world.change(name, "首班实际到岗", energy=-3)
            else:
                game.world.people[name].location = ROSTER[name]["地点"]
            game.world.people[name].observations.append(f"首班点名时我选择了「{action}」。")
            game.emit(
                "term_attendance",
                resident=name,
                action=action,
                location=game.world.people[name].location,
                decision_seq=seq,
            )
        self.closed = True
        text = (
            "首班点名：实际到联班岗位："
            + names(self.arrived)
            + "。留在原岗："
            + names(n for n in self.crew if n not in self.arrived)
            + "。"
        )
        self.register(game, "首班点名册", text, decisions)

    def step(self, game):
        if not self.command or self.closed:
            return
        age = game.minutes - self.start
        if age == 1:
            self.pass_word(game, list(self.sources))
            self.ask(game)
        elif age == 2:
            self.pass_word(game, [n for n, chain in self.sources.items() if len(chain) == 2])
            self.answer(game)
        elif age == 3:
            self.collect(game)
        elif age == 4:
            self.roll_call(game)
