"""第一天的联合交班单。传阅、签字、到场分别结算。"""
from dataclasses import dataclass, field
import json

from bunker.agents.memory import correspondence, recall
from bunker.simulation.world import DOCUMENT, NOTICE, SHIRLEY, WORKER

OPEN_MINUTE = 15  # 13:20
CLOSE_MINUTE = 25  # 13:30
DELEGATES = (WORKER, SHIRLEY)
WITH_COPY = "联合交班：附上署名问答"
WITHOUT_COPY = "联合交班：先征求签字"
RELIEF = {f"安排替岗：{name}": name for name in DELEGATES}
FORM = "我已读过午间署名问答，愿意在 13:30 到中层交接台与另一部门共同核对。"


@dataclass
class Handover:
    opened: bool = False
    closed: bool = False
    circulated: bool = False
    attached: bool = False
    queue: list = field(default_factory=list)
    signed: list = field(default_factory=list)
    entries: list = field(default_factory=list)
    arrived: list = field(default_factory=list)
    responses: dict = field(default_factory=dict)
    relief: str = ""

    def orders(self):
        if not self.opened or self.closed:
            return []
        if not self.circulated:
            return [WITH_COPY, WITHOUT_COPY]
        orders = [WITH_COPY] if not self.attached and len(self.signed) < len(DELEGATES) else []
        if not self.relief:
            orders.extend(
                label
                for label, name in RELIEF.items()
                if self.responses.get(name) == "暂缓签字" and name not in self.queue
            )
        return orders

    def circulate(self, game, order):
        if order not in self.orders():
            raise ValueError("这道传阅令现在不可执行。输入“日程”查看交班单。")
        if order in RELIEF:
            self.relief = RELIEF[order]
            text = "市长办公室为你安排了 13:30 的流动替岗。你可以重新考虑交班单；赴约只消耗 1 点精力。"
            game.deliver_mayor_letter(self.relief, text)
            self.queue.append(self.relief)
            game.emit("relief_assigned", actor="市长", recipient=self.relief, text=text)
            return
        self.circulated = True
        self.attached = order == WITH_COPY
        text = f"交班单：{FORM}"
        if self.attached:
            text += f"\n随单附上署名原文：{NOTICE}"
        self.queue = [name for name in DELEGATES if name not in self.signed]
        for name in DELEGATES:
            game.deliver_mayor_letter(name, text)
        game.emit("handover_circulated", actor="市长", recipients=list(DELEGATES), attached=self.attached)

    def step(self, game):
        if game.minutes == OPEN_MINUTE:
            self.opened = True
            game.report_to_mayor(
                WORKER, "两边换班的人想约在中层核对午间问答。请您决定是否附原文传阅交班单。" "农场先审，机械部随后，每分钟一人；13:30 按实际到场的人登记。"
            )
        if not self.opened or self.closed:
            return
        if game.minutes >= CLOSE_MINUTE:
            self.close(game)
        elif self.queue:
            self.review(game, self.queue.pop(0))

    def decision(self, game, person, occasion, options, fallback):
        resident = game.world.people[person]
        view = {
            "时机": occasion,
            "地点": resident.location,
            "属性": resident.attributes(),
            "交班单原文": FORM,
            "已送达的登记": self.entries,
            "我的见闻": recall(resident.observations, FORM),
            "我的市长通信": correspondence(game.history[person][1:], FORM),
            "可选行动": options,
        }
        messages = [
            {
                "role": "system",
                "content": f"你是{person}，正在决定是否参加联合交班。" "权衡自己的岗位、已经读到的材料和其他人的公开登记，",
            },
            {"role": "user", "content": json.dumps(view, ensure_ascii=False)},
        ]
        return game.decide(person, occasion, messages, options, fallback, legacy_format="只输出一个可选行动名称。")

    def review(self, game, name):
        read = (
            self.attached
            or name in game.world.seen
            or (name == WORKER and game.world.copied)
            or (name == SHIRLEY and game.world.copy_delivered)
        )
        options = ["签字", "暂缓签字"] if read else ["要求补件", "暂缓签字"]
        action, _, seq = self.decision(game, name, "审阅交班单", options, "暂缓签字")
        self.responses[name] = action
        if action == "签字":
            self.signed.append(name)
        entry = f"{name}登记「{action}」。"
        self.entries.append(entry)
        for resident in DELEGATES:
            game.world.people[resident].observations.append("共同传阅的交班单：" + entry)
        game.emit("handover_entry", actor=name, recipients=list(DELEGATES), text=entry)
        game.report_to_mayor(name, entry, source="联合交班单", decision_seq=seq)

    def close(self, game):
        self.closed = True
        self.queue.clear()
        for name in self.signed:
            cost = 1 if self.relief == name else 4
            options = ["赴约", "留岗"] if game.world.people[name].energy >= cost else ["留岗"]
            choice, _, seq = self.decision(game, name, "履行交班约定", options, "留岗")
            if choice == "赴约":
                self.arrived.append(name)
                resident = game.world.people[name]
                resident.location = "中层交接台"
                resident.observations.append("我已到中层交接台履行约定。")
                game.world.change(name, "到中层交接台履约", energy=-cost)
                game.emit("arrived", resident=name, location=resident.location, decision_seq=seq)
        result = "联合交班完成" if len(self.arrived) == len(DELEGATES) else "分别交班"
        details = []
        for name, department in zip(DELEGATES, ("农场", "机械部")):
            if name in self.arrived:
                details.append(department + "到场")
            elif name in self.signed:
                details.append(department + "留岗")
            else:
                details.append(department + "未签字")
        text = f"13:30 封单。{result}。{'，'.join(details)}。"
        game.emit("handover_closed", signed=list(self.signed), arrived=list(self.arrived), text=text)
        for name in dict.fromkeys([WORKER, *self.arrived]):
            game.world.people[name].observations.append("交接台签到结果：" + text)
            game.emit("registry_entry", recipient=name, text=text)
        for name in self.arrived:
            peer = SHIRLEY if name == WORKER else WORKER
            if peer in self.signed:
                present = peer in self.arrived
                game.world.change(
                    name,
                    "双方如约到场" if present else "在交接台未等到已签字的同伴",
                    trust_target=peer,
                    trust_delta=8 if present else -5,
                )
        game.report_to_mayor(WORKER, text, source="交接台签到簿")
