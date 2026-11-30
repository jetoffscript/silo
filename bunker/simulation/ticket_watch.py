"""第三班交接单的签领、催办、核对和结单。每十二分钟出一次具名对账。"""
from dataclasses import dataclass, field
import re

from bunker.simulation.desk_shift import HOME
from bunker.simulation.night import DESK
from bunker.simulation.world import ARCHIVIST, ROSTER

WINDOW = 12
HOME_START = "登记本岗工作"
RECEIPT_PREFIX = "空台后收信："
CONSIDERED = "我已考虑这一批新信，做了本轮去留决定。"
BEGIN, CLOSE, RETURN, LEAVE, REPORT, WAIT = "动手核对", "签字结单", "回台补位", "回原岗值班", "报送积单", "稍后再看"


# Only a complete, affirmative action is executable. No substring or approximate matches.
_WORK = re.compile(r"(?P<verb>(?:手动|动手|开始|着手|逐项)?核对|签字(?:办结|结单)|办结|结单)(?P<object>.*)")
_CLAIM = re.compile(r"(?:签领|领取|接手|接)(?P<owner>.+?)的(?:交接单|工单|单)")


def ticket_action(text, options, active, version=3):
    if text in options:
        return text
    phrase = re.sub(r"^(?:我现在|我来|我先|我|现在)", "", text, count=1)
    if phrase in options:
        return phrase
    if version >= 4 and phrase in ("返回原岗", "返回原岗值班") and LEAVE in options:
        return LEAVE
    claim = _CLAIM.fullmatch(phrase)
    if claim:
        label = f"接{claim['owner']}的单"
        return label if label in options else text
    work = _WORK.fullmatch(phrase)
    if work and active:
        objects = {prefix + noun for prefix in ("", "手上的", "手里的", active + "的")
                   for noun in ("交接单", "工单", "单")}
        label = BEGIN if work["verb"].endswith("核对") else CLOSE
        if label in options and (not work["object"] or work["object"] in objects):
            return label
    return text


@dataclass
class TicketWatch:
    elapsed: int = 0
    claims: dict = field(default_factory=dict)   # 08:03 后新增的签领
    started: dict = field(default_factory=dict)
    finished: dict = field(default_factory=dict)
    reminders: list = field(default_factory=list)
    reported: list = field(default_factory=list)
    home_work: dict = field(default_factory=dict)  # 当前在原岗的续班登记，人名 -> 开工分钟

    clear_memory: dict = field(default_factory=dict)  # 本人最后一次见到空簿的时刻，以及此后待考虑的来信

    @staticmethod
    def sighting_text(stamp):
        return f"我在{stamp}亲眼看过交接簿，当时所有单都已办结。"

    def observe_desk(self, game, name):
        if not game.desk_memory or not self.after_account(game):
            return
        person = game.world.people[name]
        if person.location != DESK or len(self.finished) != len(game.desk_shift.posted()):
            return
        memory = self.clear_memory.get(name)
        if memory and memory["minute"] == game.minutes and not memory["pending"]:
            return
        self.clear_memory[name] = {"minute": game.minutes, "pending": []}
        text = self.sighting_text(game.clock())
        person.observations.append(text)
        game.emit("desk_sighting", resident=name, location=DESK, text=text)

    @staticmethod
    def receipt_text(stamp, sender, text):
        return f"{RECEIPT_PREFIX}{stamp}，{sender}来信「{text}」。"

    def receive(self, game, recipient, sender, text):
        memory = self.clear_memory.get(recipient)
        if memory is not None:
            memory["pending"].append({"from": sender, "text": text, "minute": game.minutes})
            game.world.people[recipient].observations.append(self.receipt_text(game.clock(), sender, text))

    def remembered_menu(self, game, name, memory):
        person = game.world.people[name]
        signed = name in self.home_work
        actions = {}
        if person.location == ROSTER[name]["地点"] and not signed:
            actions[HOME_START] = ("home_work",)
        stamp = game.clock(memory["minute"] - game.minutes)
        task = f"你在{person.location}。" + self.sighting_text(stamp)
        if memory["pending"]:
            actions[RETURN] = ("return",)
            task += "此后新送到你、等待你考虑的消息：" + " ".join(
                f"{game.clock(m['minute'] - game.minutes)} {m['from']}来信「{m['text']}」"
                for m in memory["pending"])
            task += "你可以决定是否回台。"
        else:
            task += "没有新的待处理来信。"
        actions[WAIT] = ("wait",)
        if signed and not memory["pending"]:
            return None
        return task, actions

    def remaining(self, game):
        posted = game.desk_shift.posted()
        if game.desk_shift.phase != 3 or not posted:
            return 0
        if self.elapsed and self.elapsed % WINDOW == 0 and len(self.finished) == len(posted):
            if not game.duty_followup:
                return 0
            if self.elapsed >= 2 * WINDOW and not any(
                self.has_duty_turn(game, name) for name in game.term.crew
            ):
                return 0
        return WINDOW - self.elapsed % WINDOW

    def has_duty_turn(self, game, name):
        place = game.world.people[name].location
        if place != ROSTER[name]["地点"]:
            return place == DESK or bool(game.desk_memory and self.clear_memory.get(name, {}).get("pending"))
        signed = self.home_work.get(name)
        if game.desk_memory and name in self.clear_memory:
            return signed is None or bool(self.clear_memory[name]["pending"])
        # Letters arrive after this minute's decisions. A signer can respond on the next turn.
        return signed is None or any(
            m["to"] == name and m.get("minute", -1) >= max(signed, game.minutes - 2)
            for m in self.reminders
        )

    def after_account(self, game):
        return game.duty_followup and self.elapsed > WINDOW

    @staticmethod
    def home_entry(name):
        return f"我在{ROSTER[name]['地点']}填写了{ROSTER[name]['岗位']}的本轮值班记录。"

    def owners(self, desk):
        return {**desk.claims, **self.claims}

    def active_ticket(self, desk, name):
        return next((owner for owner, holder in self.owners(desk).items()
                     if holder == name and owner not in self.finished), None)

    def in_progress(self, desk):
        return {owner: n for n,owner in desk.working.items() if owner != HOME} | self.started

    def ledger(self, desk):
        owners, started = self.owners(desk), self.in_progress(desk)
        rows = {}
        for owner in desk.posted():
            if owner in self.finished:
                rows[owner] = self.finished[owner] + "已签字办结"
            elif owner in started:
                rows[owner] = started[owner] + "核对中"
            elif owner in owners:
                rows[owner] = owners[owner] + "已领未开工"
            else:
                rows[owner] = "待领"
        return rows

    def summary(self, desk):
        return "。".join(f"{owner}的单：{status}" for owner,status in self.ledger(desk).items()) + "。"

    def menu(self, game, name):
        desk = game.desk_shift
        person = game.world.people[name]
        received = [m for m in self.reminders if m["to"] == name]
        inbox = " ".join(f"{m['from']}此前来信：{m['text']}" for m in received[-3:])
        owners = self.owners(desk)
        active = self.active_ticket(desk, name)
        if game.desk_memory and person.location != DESK and name in self.clear_memory:
            return self.remembered_menu(game, name, self.clear_memory[name])
        if self.after_account(game) and person.location == ROSTER[name]["地点"]:
            signed = self.home_work.get(name)
            if not self.has_duty_turn(game, name):
                return None
            actions = {}
            if signed is None:
                actions[HOME_START] = ("home_work",)
            actions[RETURN] = ("return",)
            actions[WAIT] = ("wait",)
            duty = "你已在本岗登记工作。" if signed is not None else "你可以填写本轮值班记录并开始当班。"
            task = f"你人在{person.location}。{duty}也可以前往交接台，或留在这里。这里看不到交接台当前的交接簿。"
            if active:
                task += f"你手里签领了{active}的单。"
            return task + inbox, actions
        if person.location != DESK:
            if name not in desk.posted() and not active and not received and name != ARCHIVIST:
                return None
            task = ("你在" + person.location + "。你最后已经登记本岗工作。" if desk.working.get(name) == HOME
                    else f"你在{person.location}。")
            if active:
                task += f" 你曾签领{active}的单。"
            task += " 你可以留在这里，也可以自行回交接台看看有哪些单要办。" + inbox
            return task, {RETURN: ("return",), WAIT: ("wait",)}

        if self.after_account(game) and len(self.finished) == len(desk.posted()):
            return ("你仍在交接台，亲眼看到所有交接单都已签字办结。你可以回原岗或留在台边候班。" + inbox,
                    {LEAVE: ("leave",), WAIT: ("wait",)})
        actions = {}
        if active:
            label = CLOSE if active in self.in_progress(desk) else BEGIN
            actions[label] = ("work", active)
        for owner in desk.posted():
            if owner in self.finished:
                continue
            holder = owners.get(owner)
            if not holder and not active:
                actions[f"接{owner}的单"] = ("claim", owner)
            target = holder or owner
            if target == name or any(m["from"] == name and m["to"] == target and m["owner"] == owner
                                     and m["holder"] == bool(holder) for m in self.reminders):
                continue
            label = f"催{target}办单" if holder else f"请{target}补位"
            actions[label] = ("message", owner, target, bool(holder))
        if not active:
            actions[LEAVE] = ("leave",)
        if name not in self.reported:
            actions[REPORT] = ("report",)
        actions[WAIT] = ("wait",)
        task = ("你在交接台，亲眼看到的交接簿写着：" + self.summary(desk) + inbox +
                " 只能做一件事。签领后本人要先核对，再签字结单。你也可以联系同事或处理本岗事务。")
        return task, actions

    def act(self, game, name, messages):
        if game.receipt_followup and game.receipt.busy(name):
            return
        self.observe_desk(game, name)
        menu = self.menu(game, name)
        if menu is None:
            return
        task, actions = menu
        occasion = "本岗续班" if self.after_account(game) and game.world.people[name].location == ROSTER[name]["地点"] else "交接单跟进"
        action, _, seq = game.desk_shift.decide(game, name, occasion, task, list(actions), WAIT)
        # 收件只提供一次重新选择的机会。现场重读交接簿则取代更早的消息。
        if game.desk_memory and name in self.clear_memory and game.world.people[name].location != DESK:
            pending = self.clear_memory[name]["pending"]
            if pending:
                game.world.people[name].observations.append(CONSIDERED)
                pending.clear()
        verb, *args = actions[action]
        desk = game.desk_shift
        person = game.world.people[name]
        if verb == "wait":
            return
        if verb == "message":
            owner, target, holder = args
            text = (f"刚看了交接簿，{owner}的单由你签领，还没有结单，请跟进。"
                    if holder else f"刚看了交接簿，{owner}的单还在待领，方便来交接台补位吗？")
            item = {"from":name, "to":target, "owner":owner, "holder":holder, "text":text}
            if self.after_account(game):
                item["minute"] = game.minutes
            messages.append((item, seq))
            return
        if verb == "report":
            self.reported.append(name)
            game.report_to_mayor(name, "我在交接台看到的登记：" + self.summary(desk),
                                 source="居民报送积单", decision_seq=seq)
            return
        owner = args[0] if args else None
        if verb in ("return", "leave"):
            location = DESK if verb == "return" else ROSTER[name]["地点"]
            person.location = location
            self.home_work.pop(name, None)
            detail = "我已前往" + location
        elif verb == "home_work":
            self.home_work[name] = game.minutes
            detail = self.home_entry(name).removesuffix("。")
        elif verb == "claim":
            self.claims[owner] = name
            detail = f"我在交接簿签领了{owner}的单"
        elif action == BEGIN:
            self.started[owner] = name
            detail = f"我已开始逐项核对{owner}的交接记录"
        else:
            self.finished[owner] = name
            detail = f"我核对完{owner}的交接记录，签字办结"
        person.observations.append(detail + "。")
        game.world.change(name, "交接单跟进", energy=-1)
        game.emit("ticket_action", resident=name, action=action, owner=owner, location=person.location,
                  text=detail + "。", decision_seq=seq)
        if action in (RETURN, CLOSE):
            self.observe_desk(game, name)

    def step(self, game):
        for name in list(self.home_work):
            if game.world.people[name].location != ROSTER[name]["地点"]:
                del self.home_work[name]
        if not self.remaining(game):
            return
        self.elapsed += 1
        desk = game.desk_shift
        if self.elapsed % 2 and (self.after_account(game) or len(self.finished) < len(desk.posted())):
            crew = game.term.crew
            offset = (self.elapsed // 2) % len(crew)
            messages = []
            for name in crew[offset:] + crew[:offset]:
                if not self.after_account(game) and len(self.finished) == len(desk.posted()):
                    break
                self.act(game, name, messages)
            # 同一分钟只排一个动作。私信在这轮动作后送到，下轮才能据此行动。
            for item, seq in messages:
                self.reminders.append(item)
                game.world.private_message(item["from"], item["to"], item["text"], "交接台催办",
                                           owner=item["owner"], decision_seq=seq)
        if self.elapsed % WINDOW == 0:
            text = game.clock() + " 交接单对账。" + self.summary(desk)
            if self.after_account(game):
                entries = [f"{ROSTER[n]['地点']}·{n}" for n in game.term.crew if n in self.home_work]
                text += "当前原岗续班登记：" + ("、".join(entries) or "无人") + "。"
            game.term.register(game, "交接单对账", text, [])
            self.reported.clear()
