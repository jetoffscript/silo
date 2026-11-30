"""空闲居民可寄一封私信。通信不占岗，也不替任何人签字。"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass, field

from bunker.agents.memory import correspondence, recall
from bunker.simulation.world import ROSTER
from bunker.agents.inference import action_text
from bunker.simulation.work_account import reply_stances, receipt_reply, work_account

COOLDOWN = 5
ROUND = 120


@dataclass
class FreeContact:
    enabled: bool = False
    letters: list = field(default_factory=list)
    last: dict = field(default_factory=dict)

    def local(self, name):
        return [m for m in self.letters if name in (m["sender"], m["recipient"])]

    def contacts(self, game, name):
        person = game.world.people[name]
        known = {n for m in self.local(name) for n in (m["sender"], m["recipient"])}
        return [n for n, other in game.world.people.items() if n != name and
                    (n in person.trust or n in known or other.location == person.location
                     or ROSTER[n]["部门"] == ROSTER[name]["部门"])]

    def incoming(self, recipient, letter_id):
        if type(letter_id) is int and 1 <= letter_id <= len(self.letters):
            letter = self.letters[letter_id - 1]
            if letter["id"] == letter_id and letter["recipient"] == recipient:
                return letter
        return None

    def deliver(self, game, sender, recipient, text, source, *, parent=0, controlled=False, **evidence):
        letter = dict(id=len(self.letters)+1, minute=game.minutes, sender=sender, recipient=recipient,
                      text=text, reply_to=parent, handled=bool(parent) and not game.threaded_replies)
        if controlled or (parent and self.letters[parent-1].get("controlled")):
            letter["controlled"] = True
        self.letters.append(letter)
        game.world.private_message(sender, recipient, text, source, letter_id=letter["id"], reply_to=parent, **evidence)

    def reply_seed_key(self, parent):
        if not parent:
            return 0
        # A controlled conversation must not renumber unrelated residents' random draws.
        controlled = sum(bool(m.get("controlled")) for m in self.letters[:parent])
        if self.letters[parent-1].get("controlled"):
            return f"trial-{controlled}"
        return parent - controlled

    def offer(self, game, name, task, reply=None):
        now = game.minutes
        if not self.enabled or game.pump.occupied(name) or self.last.get(name) == now:
            return
        if reply is None and now - self.last.get(name, -COOLDOWN) < COOLDOWN:
            return
        if reply is not None:
            original = self.incoming(name, reply.get("id"))
            if original is None or original != reply or original["handled"]:
                return
            reply = original
        self.last[name] = now
        person = game.world.people[name]
        own = self.local(name)
        contacts = self.contacts(game, name)
        if reply:
            contacts = [reply["sender"]]
            reply["handled"] = True
        if not contacts:
            return
        view = {"时刻": game.clock(), "地点": person.location, "岗位": ROSTER[name]["岗位"],
                "属性": person.attributes(), "眼下的事": task,
                "个人经历": recall(person.observations, task),
                "我的市长通信": correspondence(game.history[name][1:], task),
                "近期私信": [[m["sender"], m["recipient"], m["text"]] for m in own[-3:]],
                "可以寄给": contacts}
        parent = reply["id"] if reply else 0
        occasion = "处理自主来信" if reply else "主动联系同事"
        options = [*contacts, "不寄信"]
        # Counterbalance directory order independently of the model's sampling stream.
        random.Random(f"{game.decision_seed}/{now}/{name}/{occasion}").shuffle(options)
        direction = dict(view, 可选行动=options)
        instruction = ("决定要不要回信。" if reply else "决定现在最值得联系哪位同事。")
        choice_messages = [{"role": "system", "content": f"你是{name}。{instruction}"
                            "结合眼下的事、职责和已有往来，从可选行动选一个姓名或不寄信。"},
                           {"role": "user", "content": json.dumps(direction, ensure_ascii=False)}]
        recipient, _, decision = game.decide(name, occasion, choice_messages, options, "不寄信", reply_to=parent, legacy_format="只输出选项原文。")
        if recipient == "不寄信":
            return
        body = self.compose(game, name, recipient, view, reply)
        if body:
            self.deliver(game, name, recipient, body, "自主回信" if parent else "主动联系",
                         parent=parent, decision_seq=decision)

    def compose(self, game, name, recipient, view, reply, *, draft=False):
        """记录模型原答和最终正文；由来信处理流程决定是否投递。"""
        now = game.minutes
        parent = reply["id"] if reply else 0
        messages = [{"role": "system", "content": f"你是{name}，已经选择单独写信给{recipient}。"
                     "根据眼下的事，用你自己的口吻写一句中文私信。直接写正文。"
                     "只说自己知道或打算做的事，信件本身不会替你办事。"},
                    {"role": "user", "content": json.dumps(view, ensure_ascii=False)}]
        if draft:
            messages[0]["content"] = f"你是{name}。起草以后可能寄给{recipient}的一句私信，只写正文。此刻没有寄出。"
        account = work_account(game, name, parent) if game.work_accounts else {}
        request = next((r for r in account.get("收到的分工请求", []) if r["信号"] == parent), None)
        if account:
            view["我的分工记录"] = account
            if request:
                messages[0]["content"] = (f"你是{name}，正在回复{recipient}给你的具名工作请求。"
                                          "根据本人的实际工作和目前可行性选择你自己的态度，只输出一个选项。")
                view["本信请求"] = request
                view["答复态度"] = reply_stances(request)
            messages[-1]["content"] = json.dumps(view, ensure_ascii=False)
        seq = game.emit("social_input", resident=name, messages=messages, recipient=recipient, reply_to=parent)
        seed = None
        try:
            if game.decision_seed is None:
                raw = game.respond(messages).strip()
            else:
                key = f"{game.decision_seed}/{now}/{name}/通信/{self.reply_seed_key(parent)}".encode()
                seed = int.from_bytes(hashlib.sha256(key).digest()[:4], "big")
                raw = game.respond.sample_action(messages, seed).strip()
        except Exception as error:
            game.emit("model_error", resident=name, detail=str(error))
            raw = ""
        body = raw
        rendering = {}
        if request:
            stance = action_text(raw)
            body = receipt_reply(account, request, stance, reply["text"]) if stance in reply_stances(request) else ""
            rendering = {"stance": stance, "text": body}
        status = "送达" if body and len(body) <= 240 else "正文无效"
        if draft and status == "送达":
            status = "存为草稿"
        game.emit("social_choice", resident=name, raw=raw, seed=seed, input_seq=seq, status=status, reply_to=parent, **rendering)
        return body if status in ("送达", "存为草稿") else ""

    def step(self, game):
        if not self.enabled:
            return
        for msg in list(self.letters):
            if not msg["handled"] and msg["minute"] < game.minutes:
                self.offer(game, msg["recipient"], msg["sender"] + "来信：" + msg["text"], msg)
        # Stagger ordinary opportunities. Work decisions and incoming mail can also wake anyone.
        people = list(game.world.people)
        for i, name in enumerate(people):
            if game.minutes % ROUND == i * ROUND // len(people):
                self.offer(game, name, "查看本岗近况，决定是否有事需要联系同事。")

    def validate(self, people, now):
        if type(self.enabled) is not bool or not isinstance(self.letters, list) or not isinstance(self.last, dict):
            raise ValueError("无效的居民通信记录。")
        if any(n not in people or type(t) is not int or not 0 <= t <= now for n,t in self.last.items()):
            raise ValueError("无效的通信时刻。")
        for i,m in enumerate(self.letters, 1):
            s, r, body = m["sender"], m["recipient"], m["text"]
            parent = m["reply_to"]
            if not (s in people and r in people and s != r and m["id"] == i
                    and type(m["minute"]) is int and 0 <= m["minute"] <= now and type(m["handled"]) is bool
                    and type(parent) is int and 0 <= parent < i and isinstance(body,str) and body.strip()
                    and f"{s}给我的自主私信：{body}" in people[r].observations
                    and f"我给{r}发出自主私信：{body}" in people[s].observations):
                raise ValueError("私信与收发记录不符。")
            if parent:
                p = self.letters[parent-1]
                if (p["recipient"], p["sender"]) != (s,r) or not p["handled"] or p["minute"] >= m["minute"]:
                    raise ValueError("回信与原件不符。")
