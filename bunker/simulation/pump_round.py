"""第二班的泵房巡检。到场、占用工时、当地签入和申请延期分别记账。"""
from __future__ import annotations
from dataclasses import dataclass, field
from bunker.simulation.duty_site import MECHANICAL, SITES
from bunker.simulation.kit_desk import KitSlip
from bunker.simulation.night import DESK
from bunker.simulation.world import ROSTER

PUMP = "下层泵房"
TRANSIT = "去下层泵房途中"
POINTS = ("运行记录", "仪表读数")
ROLES = ("泵房巡检员", "夜班师傅", "检修学徒")
WORK = 2
LIMIT = 7
GRACE = 4
GO, NOTE, ASK, WAIT = "前往泵房", "记下误期风险", "向市长申请延期", "暂候"
EXTEND, KEEP = "巡检：批准延期四分钟", "巡检：维持原期限"
ORDERS = (EXTEND, KEEP)


def crew_for(people, spec=MECHANICAL):
    return [n for n,r in ROSTER.items() if n in people and r["部门"] == spec.department and r["岗位"] in spec.roles]


def travel_time(location, spec=MECHANICAL):
    if location == spec.site:
        return 0
    return 3 if location == DESK else 1


def signature(name, point, clock, spec=MECHANICAL):
    return f"{clock}，{name}在{spec.site}核对{point}满两分钟，已签入巡检表。"


@dataclass
class PumpRound:
    opened: int = -1
    ready: dict = field(default_factory=dict)  # 下一次有空查看巡检单
    travel: dict = field(default_factory=dict)
    active: dict = field(default_factory=dict)  # 项目 -> [经办人, 开始分钟]
    done: dict = field(default_factory=dict)    # 项目 -> [签字人, 完成分钟]
    notices: dict = field(default_factory=dict) # 本人实际收到的最后一封进度私信
    helped: dict = field(default_factory=dict)  # 发件人 -> 已求助对象
    concerns: list = field(default_factory=list)
    requests: list = field(default_factory=list)
    ruling: str = ""
    closed: bool = False
    kit: KitSlip | None = None

    department: str = "机械部"

    @property
    def spec(self):
        return SITES[self.department]

    @property
    def deadline(self):
        return self.opened + LIMIT + (GRACE if self.ruling == EXTEND else 0)

    def occupied(self, name):
        if self.kit and self.kit.worker == name and not self.kit.signed:
            return True
        return name in self.travel or any(worker == name for worker, _ in self.active.values())

    def orders(self, game):
        if self.requests and not self.ruling and not self.closed and game.minutes < self.deadline:
            return list(ORDERS)
        return []

    def calendar(self, game):
        if not game.pump_enabled or not game.term.closed or not crew_for(game.world.people, self.spec):
            return []
        if self.opened < 0:
            start = game.night.milestones()[0] + 1
            return [(start, f"{self.spec.short}巡检发单")] if game.minutes < start else []
        kit_dates = [(self.kit.due, f"{self.spec.material}交接收单")] if self.kit and game.minutes < self.kit.due else []
        if self.closed:
            return kit_dates
        return kit_dates + [(t,label) for t,label in ((self.deadline,f"{self.spec.short}巡检截止"),(self.deadline + GRACE,"逾期移交"))
                if t > game.minutes]

    def open(self, game):
        self.opened = game.minutes
        crew = crew_for(game.world.people, self.spec)
        text = (f"{self.spec.department}第二班巡检单。请到{self.spec.site}核对{self.spec.points[0]}和{self.spec.points[1]}，每项连续占用两分钟，可分工。"
                f"截止{game.clock(LIMIT)}；逾期四分钟仍未完成的项目移交。可承办人：{'、'.join(crew)}。发单时两项均未签。")
        for n in crew:
            place = game.world.people[n].location
            self.ready[n] = game.minutes + min(2, travel_time(place, self.spec))
            game.world.people[n].observations.append(text)
        game.emit("pump_open", site=self.spec.site, points=list(self.spec.points), work_minutes=WORK, deadline=self.deadline,
                  recipients=crew, text=text)

    def rule(self, game, command):
        self.ruling = command
        text = f"{self.spec.short}巡检审批：{command}。有效截止为{game.clock(self.deadline-game.minutes)}。"
        for n in self.ready:
            game.deliver_mayor_letter(n, text, kind="pump_ruling")
        game.emit("pump_ruling", actor="市长", text=text, deadline=self.deadline)

    def settle(self, game):
        now = game.minutes
        if self.kit:
            self.kit.settle(game)
        for n,eta in list(self.travel.items()):
            person = game.world.people[n]
            if person.location != self.spec.transit:
                del self.travel[n]
                game.emit("pump_interrupted", resident=n, text="行程被其他事务打断。")
            elif eta == now:
                person.location = self.spec.site
                del self.travel[n]
                text = f"抵达{self.spec.short}巡检台。"
                if self.closed:
                    signed = "、".join(p for p in self.spec.points if p in self.done) or "无"
                    text += f"我看到巡检已结单，签入项：{signed}。"
                person.observations.append(text)
                game.emit("pump_arrival", resident=n, location=self.spec.site, text=text)
        signed = []
        for point,(n,start) in list(self.active.items()):
            person = game.world.people[n]
            if person.location != self.spec.site:
                del self.active[point]
                game.emit("pump_interrupted", resident=n, point=point, text="离场，中断本项核对。")
            elif now == start + WORK:
                del self.active[point]
                self.done[point] = [n, now]
                signed.append((n, point))
                text = signature(n, point, game.clock(), self.spec)
                person.observations.append(text)
                game.world.change(n,f"完成{self.spec.short}巡检",energy=-2)
                game.emit("pump_entry", resident=n, point=point, start=start, location=self.spec.site,
                          minutes_worked=WORK, text=text)

        if game.pump_progress and signed and len(self.done) < len(self.spec.points) and now < self.deadline + GRACE:
            for worker, point in signed:
                if game.pump_assignment:
                    self.act(game, worker, [], continuation=True)
                self.share_progress(game, worker, point)

    def share_progress(self, game, worker, point):
        peers = [n for n in self.ready if n != worker]
        targets = {f"告诉{n}": [n] for n in peers}
        if len(peers) > 1:
            targets["告诉其他承办人"] = peers
        targets["告诉市长"] = ["市长"]
        targets["暂不通报"] = []
        text = f"{game.clock()}，我在{self.spec.short}签完了{point}。"
        remaining = [p for p in self.spec.points if p not in self.done]
        text += f"巡检簿上尚未签字：{'、'.join(remaining)}。"
        assignment = None
        instruction = "接下来的工作另行决定。"
        if game.pump_assignment:
            other, = remaining
            if other in self.active:
                actor, start = self.active[other]
                assignment = {"point": other, "worker": actor, "start": start}
                text += (f"{actor}已经接手{other}，正在{self.spec.short}核对，"
                         f"预计{game.clock(start+WORK-game.minutes)}签字。")
            else:
                text += f"{other}目前无人接手。"
            instruction = "私信只送到你选中的收件人。"
        task = (f"你刚在巡检簿上签字。可发送的进度是「{text}」"
                f"同一张巡检单还发给了{'、'.join(peers) or '其他人暂缺'}。"
                f"现在决定谁需要收到这条进度，也可以暂不通报。{instruction}")
        action, _, seq = game.civic_decision(worker, "签后通报巡检进度", task, list(targets), "暂不通报")
        for recipient in targets[action]:
            if recipient == "市长":
                game.report_to_mayor(worker, text, source=f"{self.spec.short}巡检进度", decision_seq=seq)
            else:
                self.deliver_notice(game, worker, recipient, text, list(self.done), f"{self.spec.short}巡检进度", seq, assignment)

    def deliver_notice(self, game, sender, recipient, text, known, source, seq, assignment=None):
        # A later request for help cannot erase a signature already reported to this recipient.
        previous = self.notices.get(recipient)
        if game.pump_progress and previous:
            known = [p for p in self.spec.points if p in known or p in previous["done"]]
        if previous and source == f"{self.spec.short}巡检求援":
            assignment = previous.get("assignment")
        self.notices[recipient] = {"from": sender, "text": text, "done": known}
        if assignment is not None:
            self.notices[recipient]["assignment"] = assignment
        game.world.private_message(sender, recipient, text, source, decision_seq=seq)

    def act(self, game, name, letters, *, continuation=False):
        now = game.minutes
        person = game.world.people[name]
        site = person.location == self.spec.site
        distance = travel_time(person.location, self.spec)
        letter = self.notices.get(name)
        known = list(self.done) if site else (letter["done"] if letter else [])
        available = [p for p in self.spec.points if p not in known and (not site or p not in self.active)]
        assignment = letter.get("assignment") if letter and not site else None
        expected = None
        if assignment:
            expected = assignment["start"] + WORK
            if now < expected:
                available = [p for p in available if p != assignment["point"]]
        # Only a person at the desk sees other people's starts and signatures live.
        estimate = now + distance + len(available) * WORK
        if expected is not None and not available and now < expected:
            estimate = expected
        if site:
            estimate = max([estimate, *(start+WORK for _,start in self.active.values())])
        slack = self.deadline - estimate
        actions = {}
        if site:
            evidence = "现场巡检簿：" + "、".join(
                f"{p}由{self.done[p][0]}已签" if p in self.done else
                f"{p}由{self.active[p][0]}正在核对" if p in self.active else f"{p}待办" for p in self.spec.points)
            actions.update({f"核对{p}":("start",p) for p in available})
        else:
            evidence = f"你不在{self.spec.short}。发单时两项均未签，目前只能依据收到的消息判断。"
            actions[f"前往{self.spec.short}"] = ("go",None)
        if letter:
            evidence += f" 最近收到{letter['from']}的私信：「{letter['text']}」。"
            if game.pump_progress and known and not site:
                evidence += f" 你已从来信确认签完：{'、'.join(known)}。"
        if assignment:
            progress = "尚在预计工时内" if now < expected else "预计时间已到，你还没有收到签字确认"
            evidence += f" 据先前通报，{assignment['worker']}接手了{assignment['point']}，{progress}。"
        desk_view = None
        if self.kit and person.location == DESK and now <= self.kit.due:
            desk_view = self.kit.observe(game, name)
            if self.kit.available(now):
                actions[self.spec.check] = ("kit", None)
        risk = slack <= WORK and bool(available)
        if risk and not continuation:
            if name not in self.concerns:
                actions[NOTE] = ("note",None)
            for n in self.ready:
                if n != name and n not in self.helped.get(name,[]):
                    actions[f"请{n}支援"] = ("help",n)
            if name not in self.requests and not self.ruling and now < self.deadline:
                actions[ASK] = ("ask",None)
        actions[WAIT] = ("wait",None)
        task = (f"你是{ROSTER[name]['岗位']}。{evidence} 本班截止{game.clock(self.deadline-now)}。"
                f"路程{distance}分钟，每项核对占用两分钟。按你知道的进度，若未分工的项目靠你一人，"
                f"预计{game.clock(estimate-now)}收工。结合你手里的排班和本岗责任选一个行动。")
        if continuation:
            task += "你刚签完上一项。选择核对会立即开工，选择暂候会把尚未接手的项目留在巡检台。"
        if expected is not None and not available and now < expected:
            task = (f"你是{ROSTER[name]['岗位']}。{evidence} 截止{game.clock(self.deadline-now)}。"
                    f"按收到的安排预计{game.clock(expected-now)}收工。去{self.spec.short}需{distance}分钟。"
                    "结合排班和本岗责任，决定是否前往。")
        if desk_view:
            comparison = (f"你在交接台看到：{desk_view} 如果现在出发，{game.clock(distance)}到{self.spec.short}。")
            evidence += " " + comparison
            task += " " + comparison
        game.emit("pump_view", resident=name, location=person.location, known_done=known,
                  available=available, slack=slack, risk=risk, evidence=evidence)
        action, _, seq = game.civic_decision(
            name, f"{self.spec.short}限时巡检", task, list(actions), WAIT,
            compare_departure=not site and self.spec.check in actions,
        )
        verb,target = actions[action]
        self.ready[name] = now + 2
        if verb in ("note","help","ask") and name not in self.concerns:
            self.concerns.append(name)
            text = f"我担心{self.spec.short}巡检赶不上截止，选择了「{action}」。"
            person.observations.append(text)
            game.emit("pump_concern", resident=name, action=action, slack=slack, decision_seq=seq)
        if verb == "kit":
            self.kit.begin(game, name, seq)
        elif verb == "go":
            self.travel[name] = self.ready[name] = now + distance
            origin = person.location
            person.location = self.spec.transit
            person.observations.append(f"我从{origin}出发去{self.spec.short}巡检。")
            game.emit("pump_depart", resident=name, origin=origin, **({"site": self.spec.site} if self.spec != MECHANICAL else {}), eta=now+distance, decision_seq=seq)
        elif verb == "start":
            self.active[target] = [name,now]
            game.emit("pump_start", resident=name, point=target, location=self.spec.site, decision_seq=seq)
        elif verb in ("help","ask"):
            text = (f"我在{person.location}。我能确认已签的项目：{'、'.join(known) or '暂无'}。"
                    f"若靠我独办，预计{game.clock(estimate-now)}收工，期限{game.clock(self.deadline-now)}。")
            if verb == "help":
                self.helped.setdefault(name,[]).append(target)
                letters.append((name,target,text+f"请来{self.spec.short}分担巡检。",known,seq))
            else:
                self.requests.append(name)
                game.report_to_mayor(name,text+"请求将巡检期限延后四分钟。",source="巡检延期申请",decision_seq=seq)

    def report(self, game, heading):
        entries = [f"{p}：{self.done[p][0]} {game.clock(self.done[p][1]-game.minutes)[-5:]}"
                   if p in self.done else f"{p}：未完成" for p in self.spec.points]
        text = heading + "。" + "；".join(entries) + "。"
        game.term.register(game,f"{self.spec.short}巡检回执",text,[])

    def step(self, game):
        if not game.pump_enabled or not game.night.attendance:
            return
        if self.opened < 0:
            if game.minutes != game.night.milestones()[0]+1 or not crew_for(game.world.people, self.spec):
                return
            self.open(game)
        if game.kit_duty and self.kit is None and game.minutes == self.opened + 2:
            self.kit = KitSlip(posted=game.minutes, material=self.spec.material)
            game.emit("kit_posted", location=DESK, due=self.kit.due, text=f"第二班巡检{self.spec.material}交接单到台。")
        if self.closed:
            self.follow_desk(game)
            return
        if len(self.done) == len(self.spec.points):
            self.closed = True
            self.report(game, f"{self.spec.short}巡检按时完成" if game.minutes <= self.deadline else f"{self.spec.short}巡检逾期补齐")
            self.follow_desk(game)
            return
        if game.minutes == self.deadline:
            self.report(game,f"{self.spec.short}巡检到期，缺项仍可补做四分钟")
        if game.minutes == self.deadline + GRACE:
            self.closed = True
            for point,(n,_) in self.active.items():
                game.emit("pump_interrupted", resident=n, point=point, text="交接时间到，本项工时不足，未签入。")
            self.active.clear()
            self.report(game,f"{self.spec.short}巡检移交，未签项目留待下一班")
            return
        letters = []
        for name in self.ready:
            if self.ready[name] <= game.minutes and not self.occupied(name):
                self.act(game,name,letters)
        for sender,recipient,text,known,seq in letters:
            self.deliver_notice(game, sender, recipient, text, known, f"{self.spec.short}巡检求援", seq)

    def follow_desk(self, game):
        if not self.kit or not self.kit.available(game.minutes):
            return
        for name, ready in self.ready.items():
            if ready > game.minutes or game.world.people[name].location != DESK or self.occupied(name):
                continue
            action, _, seq = game.civic_decision(name, f"第二班{self.spec.material}交接", self.kit.observe(game, name), [self.spec.check, WAIT], WAIT)
            self.ready[name] = game.minutes + 2
            if action == self.spec.check:
                self.kit.begin(game, name, seq)
                break
