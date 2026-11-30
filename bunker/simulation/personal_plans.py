"""私人待办。只有实际寄出的原文才能进入收件人的经历。"""
import json
from dataclasses import dataclass, field
from bunker.agents.memory import correspondence, recall
from bunker.simulation.world import ROSTER

LATER = "一小时后"
TOMORROW = "明早八点"
SKIP = "暂不安排"


def deadline(now, when):
    if when == LATER:
        return now + 60
    today = (now + 785) // 1440
    return (today + 1) * 1440 + 480 - 785


@dataclass
class PersonalPlans:
    pending: dict = field(default_factory=dict)
    reviewed: dict = field(default_factory=dict)

    def view(self, game, name, cue):
        person = game.world.people[name]
        return {
            "时刻": game.clock(),
            "地点": person.location,
            "岗位": ROSTER[name]["岗位"],
            "属性": person.attributes(),
            "个人经历": recall(person.observations, cue),
            "我的市长通信": correspondence(game.history[name][1:], cue),
        }

    def choose(self, game, name, occasion, task, view, options, fallback):
        messages = [
            {"role": "system", "content": f"你是{name}。{task}"},
            {"role": "user", "content": json.dumps(dict(view, 可选行动=options), ensure_ascii=False)},
        ]
        return game.decide(name, occasion, messages, options, fallback, legacy_format="只输出选项。")[0]

    def form(self, game, name):
        if not game.contact.enabled or name in self.pending:
            return
        person = game.world.people[name]
        evidence = [len(person.observations), len(game.history[name])]
        if evidence == self.reviewed.get(name) or not person.observations:
            return
        self.reviewed[name] = evidence
        view = self.view(game, name, person.observations[-1])
        when = self.choose(
            game, name, "个人计划时间", "有什么事值得以后联系一个人？选办理时间，或暂不安排。", view, [SKIP, LATER, TOMORROW], SKIP
        )
        if when == SKIP:
            return
        peers = game.contact.contacts(game, name)
        target = self.choose(game, name, "个人计划对象", "决定届时联系谁。", view, [*peers, SKIP], SKIP)
        if target == SKIP:
            return
        view["眼下的事"] = "为自己的私人待办起草一封以后才考虑寄出的信。根据本人经历写清要商量什么。"
        body = game.contact.compose(game, name, target, view, None, draft=True)
        if body:
            note = dict(created=game.minutes, due=deadline(game.minutes, when), recipient=target, text=body)
            self.pending[name] = note
            game.emit("plan_created", resident=name, **note)

    def step(self, game):
        if not game.contact.enabled:
            return
        for name, note in list(self.pending.items()):
            if note["due"] > game.minutes or game.pump.occupied(name) or game.receipt.busy(name):
                continue
            view = self.view(game, name, note["text"])
            view["我的待办"] = dict(note)
            action = self.choose(
                game, name, "重审个人计划", "重新考虑这份草稿，结合当前岗位和新消息决定。", view, ["寄出", LATER, TOMORROW, "放弃"], LATER
            )
            if action in (LATER, TOMORROW):
                note["due"] = deadline(game.minutes, action)
            else:
                del self.pending[name]
            game.emit("plan_review", resident=name, action=action, **note)
            if action == "寄出":
                game.contact.deliver(game, name, note["recipient"], note["text"], "个人计划寄信")
        # Each resident has one staggered review per day; only genuinely new experiences trigger formation.
        names = list(game.world.people)
        index = game.minutes % 1440
        if index < len(names):
            name = names[index]
            if not game.pump.occupied(name) and not game.receipt.busy(name):
                self.form(game, name)


def plan_contact(text, options):
    """Only accept a complete, singular address to a currently available resident."""
    for name in options:
        if text in (f"联系{name}", f"通知{name}", f"与{name}联系", f"给{name}写信"):
            return name
    return text
