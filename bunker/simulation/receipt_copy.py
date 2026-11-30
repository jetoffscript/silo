"""第二班已归档的缺签回执。副本可翻阅，下一班可另行补签。"""
from dataclasses import dataclass, field
from bunker.simulation.night import DESK
from bunker.simulation.kit_desk import MINUTES
from bunker.simulation.world import ARCHIVIST, ROSTER
from bunker.agents.memory import recall
import json

READ, PASS, WORK = "翻阅副本", "继续值班", "在台核对补签"
RETURN = "前往交接台核对补签"
TRANSIT = "前往交接台途中"
FORWARD = "转交回执给"


@dataclass
class ReceiptFollowup:
    copy: bool = False
    offered: list = field(default_factory=list)
    readers: list = field(default_factory=list)
    heard: dict = field(default_factory=dict)
    considered: dict = field(default_factory=dict)
    worker: str = ""
    start: int = -1
    signed: bool = False
    travel: dict = field(default_factory=dict)

    def busy(self, name):
        return name in self.travel or (name == self.worker and not self.signed)

    def choose(self, game, name, task, options):
        p = game.world.people[name]
        view = dict(
            时刻=game.clock(),
            地点=p.location,
            岗位=ROSTER[name]["岗位"],
            属性=p.attributes(),
            个人经历=recall(p.observations, task),
            眼下的事=task,
            可选行动=options,
        )
        messages = [
            dict(role="system", content=f"你是{name}。结合手头的事选择一项。"),
            dict(role="user", content=json.dumps(view, ensure_ascii=False)),
        ]
        return game.decide(name, "缺签回执" + ("翻阅" if READ in options else "处置"), messages, options, PASS)[0]

    def step(self, game):
        kit = game.pump.kit
        now = game.minutes
        if not kit or kit.signed or now <= kit.due:
            return
        roll = game.revision.roll_at(game)
        end = roll + 720
        if now > end:
            return
        people = game.world.people
        for name, arrival in list(self.travel.items()):
            if now >= arrival:
                del self.travel[name]
                if people[name].location == TRANSIT:
                    people[name].location = DESK
                    phases = self.considered.get(name, [])
                    if "到台" in phases:
                        phases.remove("到台")
                    game.emit("supplement_arrival", resident=name, location=DESK)
        if self.worker and not self.signed:
            if people[self.worker].location != DESK:
                game.emit("supplement_interrupted", resident=self.worker)
                self.worker, self.start = "", -1
            elif now == self.start + MINUTES:
                self.signed = True
                text = f"{game.clock()}，{self.worker}在{DESK}连续核对三分钟，补签第二班{kit.material}交接单。"
                people[self.worker].observations.append(text)
                game.emit("supplement_signed", resident=self.worker, text=text)
                game.term.register(game, "交接单补签回执", text, [])
        original = kit.receipt(game)
        # Freeze knowledge before this minute's choices. Newly acquired copies wake their holders next tick.
        sources = dict(self.heard)
        sources.update(dict.fromkeys(self.readers, "现场副本"))
        if ARCHIVIST in people and original in people[ARCHIVIST].observations:
            sources.setdefault(ARCHIVIST, "档案登记")
        for name, p in people.items():
            if game.pump.occupied(name) or self.busy(name):
                continue
            at_desk = p.location == DESK
            if self.copy and at_desk and name not in self.offered:
                self.offered.append(name)
                if self.choose(game, name, "台上多了一份归档文书，封面没有写内容。", [READ, PASS]) == READ:
                    self.readers.append(name)
                    p.observations.append("我在交接台翻阅了副本：" + original)
                    game.emit("receipt_read", resident=name, location=DESK, text=original)
            if name not in sources:
                continue
            phase = "下班" if now < roll else ("到台" if at_desk else "当班")
            if phase in self.considered.setdefault(name, []):
                continue
            self.considered[name].append(phase)
            peers = game.contact.contacts(game, name)
            options = [FORWARD + n for n in peers] if game.contact.enabled else []
            if roll <= now <= end - MINUTES and at_desk and not self.worker:
                options.append(WORK)
            distance = 3 if p.location == game.pump.spec.site else 1
            if not at_desk and roll <= now <= end - MINUTES - distance:
                options.append(RETURN)
            task = f"你已从{sources[name]}取得这份原始回执：{original} 下一班在台核对三分钟可以补签。"
            if at_desk and self.worker:
                task += f"在台记录显示{self.worker}已接手。"
            if RETURN in options:
                task += f"去交接台需{distance}分钟，到台可查看是否仍待补办。"
            action = self.choose(game, name, task, [*options, PASS])
            if action == WORK:
                self.worker, self.start = name, now
                game.emit("supplement_start", resident=name, location=DESK)
            elif action == RETURN:
                self.travel[name] = now + distance
                game.emit("supplement_depart", resident=name, origin=p.location, arrival=self.travel[name])
                p.location = TRANSIT
                game.ticket_watch.home_work.pop(name, None)
            elif action.startswith(FORWARD) and action[len(FORWARD) :] in peers:
                to = action[len(FORWARD) :]
                self.heard.setdefault(to, name)
                game.contact.deliver(game, name, to, original, "缺签回执转交", receipt_via=sources[name])
