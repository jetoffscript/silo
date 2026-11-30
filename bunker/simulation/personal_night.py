"""居民在交接中安排自己的空档。值班表只约束时间和接触机会。"""
from dataclasses import dataclass, field

from bunker.simulation.night import ORIGINAL, REST, UNCONFIRMED, LATER, QUIET, REPORT, Night, next_preparation, order_text
from bunker.simulation.night_reply import DIRECT, TERM_ANSWER, changes_term, contacts, learn, local_answer, process_relays
from bunker.simulation.term import ATTEND, HOLD, ONE, REVIEW
from bunker.simulation.world import ARCHIVIST, ROSTER

SOON, AFTER = "就近找空档", "等交接完再办"


@dataclass
class PersonalNight(Night):
    routine_version: int = 2
    appointments: dict = field(default_factory=dict)  # resident -> absolute minute
    contacted: dict = field(default_factory=dict)  # only actual outward inquiries
    receipts: dict = field(default_factory=dict)  # last delivered reply to my own night inquiry

    answers: dict = field(default_factory=dict)

    def mayor_reply(self, game, name, body):
        if self.done or DIRECT not in self.contacted.get(name, ()) or not TERM_ANSWER.fullmatch(body):
            return None
        learn(game, name, DIRECT, len(game.mayor_mail) - 1)
        return f"收到，您给我的排班答复是「{body}」。"

    def attendance_evidence(self, game, name):
        if name not in self.answers:
            return ""
        relation = "不同" if changes_term(game, name) else "一致"
        return f"{local_answer(game, name)}这份答复与书面排班单的期限{relation}。请选择你实际要去的地方。"

    def reply_text(self, game, name, sender, chain):
        if chain and len(chain) > 1 and sender == chain[-2]:
            own = super().reply_text(game, name, sender, None)
            record = own + "关于原约定，我知道的消息来自你，没有独立来源。"
        else:
            record = super().reply_text(game, name, sender, chain)
        if name in game.revision.delivered:
            record += game.revision.document(game, name)
        return record + local_answer(game, name)

    def quoted_answer(self, name):
        return self.answers.get(name, {}).get("mail")

    def receive_reply(self, game, name, sender, record, chain, seq, quoted=None):
        super().receive_reply(game, name, sender, record, chain, seq)
        self.receipts[sender] = [name, record]
        if quoted is not None:
            learn(game, sender, name, quoted)

    def source(self, game, name):
        return game.term.sources.get(name) or self.sources.get(name) or []

    def evidence(self, game, name):
        chain = self.source(game, name)
        lines = [f"我收到的排班单写着「{order_text(game.term)}」。"]
        if chain:
            who = "我参加协调时记下" if len(chain) == 1 else f"{chain[-2]}私下告诉我"
            lines.append(f"{who}的原约定是试行一班。")
        if name in game.revision.delivered:
            lines.append(game.revision.document(game, name))
        return "".join(lines)

    def work(self, game, name):
        person = game.world.people[name]
        joint = name in game.term.arrived
        work = "在联班交接台办首班交接" if joint else f"在{ROSTER[name]['地点']}办本岗交接"
        minutes = 4 if joint else 1
        if name in self.attendance:
            duty = self.attendance[name]
            work, minutes = {
                ATTEND: ("在联班交接台值第二班", 4),
                ORIGINAL: (f"在{ROSTER[name]['地点']}值第二班", 1),
                REST: ("本班正在休息", 0),
                UNCONFIRMED: ("第二班尚未签到", 1),
            }[duty]
            if game.pump.opened >= 0 and name in game.pump.ready and person.location == game.pump.spec.site:
                work, minutes = f"在{game.pump.spec.site}值班", 1
        if game.term.choices[name] == HOLD:
            work += "，自己的排班单尚未回签"
            minutes += 2
        # A lower energy level means more time to finish the same handover.
        minutes += (100 - person.energy) // 15
        return work, minutes

    def plan(self, game):
        for name in game.term.crew:
            person = game.world.people[name]
            work, minutes = self.work(game, name)
            windows = {SOON: minutes, AFTER: 15 + minutes, LATER: 255 + minutes}
            times = "；".join(f"{label} {game.clock(delay)}" for label, delay in windows.items())
            task = (f"你是{ROSTER[name]['岗位']}，正在{work}。本人回签记录是「{game.term.choices[name]}」。"
                    f"{self.evidence(game, name)} 如果现有材料足够，可以安心交班；若有要弄清的事，"
                    f"为自己留一个合适的空档。{times}。当前精力{person.energy}。")
            action, _, seq = game.civic_decision(name, "安排个人交接", task, [QUIET, *windows], QUIET)
            due = None
            if action in windows:
                due = game.minutes + windows[action]
                self.appointments[name] = due
            game.emit("night_plan", resident=name, action=action, due=due, duty=work, decision_seq=seq)

    def letter(self, game, name, mayor):
        body = self.evidence(game, name)
        chain = self.source(game, name)
        if name in self.answers:
            body += local_answer(game, name)
            if name in game.revision.delivered:
                question = "我已经收到更正单，还有交接手续要补吗？" if mayor else "你也收到书面更正单了吗？"
            elif changes_term(game, name):
                question = "答复和手里的期限不同，需要改签纸面排班单吗？" if mayor else "你手里的排班单改过期限吗？"
            else:
                question = "期限已核实，我还要补办什么交接手续吗？" if mayor else "期限已核实，你那边交接还有什么待办？"
        elif chain and game.term.command != ONE:
            question = "两份期限不同，这一班按哪份交接？" if mayor else "你有没有收到改期限的说明？"
        elif not chain:
            question = "能给我协调时的原约定吗？"
        elif game.term.choices[name] in (HOLD, REVIEW):
            question = "我的回签还没办妥，到点怎么交回原岗？"
        else:
            question = "期限和原约定一致，还需要我办哪项交接？"
        work = "首班去了联班交接台" if name in game.term.arrived else "首班留在原岗"
        past = self.contacted.get(name, [])
        if past:
            if name in self.receipts:
                peer, reply = self.receipts[name]
                body += f"我问过{peer}，收到的回信是「{reply}」。"
            else:
                body += f"我问过{past[-1]}，还没收到答复。"
        return f"我是{ROSTER[name]['岗位']}，{work}。{body}{question}"

    def act(self, game, due):
        deliveries = []
        for name in due:
            del self.appointments[name]
            past = self.contacted.get(name, [])
            person = game.world.people[name]
            peers = [n for n in contacts(game, name) if n not in past]
            targets = {"私询" + n: n for n in peers}
            social = "、".join(f"{n}（{ROSTER[n]['岗位']}，信任{person.trust.get(n,50)}）" for n in peers)
            mayor_text = self.letter(game, name, True)
            peer_text = self.letter(game, name, False)
            work, _ = self.work(game, name)
            task = (f"现在是{game.clock()}，你{work}。你给自己留了一个核对排班的空档。"
                    f"你的回签是「{game.term.choices[name]}」。最近已联系：{'、'.join(past) or '无人'}。"
                    f"读本人的最新收信。事情已清楚或有别的工作就暂不联系。"
                    f"熟人：{social}。市长信任{person.trust.get('市长',50)}。"
                    f"找同事会寄出「{peer_text}」；找市长会寄出「{mayor_text}」。")
            occasion = "夜间复核" if game.minutes >= self.prepare_at + 255 else "空档核对排班"
            action, _, seq = game.civic_decision(name, occasion, task, [QUIET, *targets, REPORT], QUIET)
            if action == REPORT:
                self.contacted.setdefault(name, []).append("市长")
                game.report_to_mayor(name, mayor_text, source="夜班核实", decision_seq=seq)
            elif action in targets:
                deliveries.append((name, targets[action], peer_text, self.source(game, name), self.quoted_answer(name), seq))
        for name, recipient, text, chain, mail, seq in deliveries:
            self.contacted.setdefault(name, []).append(recipient)
            game.world.private_message(name, recipient, text, "夜班核实", decision_seq=seq)
            if mail is not None:
                learn(game, recipient, name, mail)
            if chain and recipient not in chain and not self.source(game, recipient):
                self.sources[recipient] = [*chain, recipient]
            self.receipts.pop(name, None)
            self.waiting[name] = recipient
            # Check once after allowing time for a reply, whether or not one comes.
            if len(self.contacted[name]) == 1:
                _, minutes = self.work(game, name)
                self.appointments[name] = game.minutes + 15 + minutes

    def step(self, game):
        if not game.term.closed or self.done:
            return
        if self.prepare_at < 0:
            self.prepare_at = next_preparation(game.minutes)
        age = game.minutes - self.prepare_at
        if age == 0:
            self.plan(game)
        if self.answers:
            process_relays(game)
        if age == 15:
            self.roll_call(game)
        if self.waiting:
            self.answer(game, retry_at_midnight=False)
        due = []
        for name, minute in self.appointments.items():
            if minute == game.minutes:
                if game.pump.occupied(name):
                    self.appointments[name] = minute + 1
                else:
                    due.append(name)
        if due:
            self.act(game, due)
        if age == 615:
            game.report_to_mayor(ARCHIVIST, self.register_text(), source="夜班晨报")
            self.done = True
