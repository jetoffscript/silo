"""次晨检修。两个现场时段，三份需求，主水表的同班读数可以交叉核对。"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
import re

from bunker.simulation.world import ARCHIVIST, SHIRLEY, WORKER

MORNING = 18 * 60 + 55  # 从第 1 天 13:05 起算，到次日 08:00
END = MORNING + 10
DEPARTMENT = {SHIRLEY: "机械部", WORKER: "农场", ARCHIVIST: "IT部"}
PAIRS = tuple(combinations(DEPARTMENT, 2))
ORDERS = {f"派工：{DEPARTMENT[a]}、{DEPARTMENT[b]}": (a, b) for a, b in PAIRS}
ORDERS.update({f"派工：{DEPARTMENT[b]}、{DEPARTMENT[a]}": (b, a) for a, b in PAIRS})
REQUESTS = {
    SHIRLEY: "机械部需要今早的主水表读数来复核水泵。我申请一个现场时段。",
    WORKER: "农场要核对灌溉进水，机械部和我查的是同一块主水表。我申请一个时段，也能用同班同事签收的读数。",
    ARCHIVIST: "上层应急照明值班册要到档案室核对。我申请一个时段；这份值班册需要我本人签收。",
}
WATER_RECORD = "W-07，今早主水表读数已核对"
ARCHIVE_RECORD = "L-03，今早应急照明值班册已核对"


def dispatch_targets(command):
    if not re.match(r"^派工\s*[：:]", command):
        return None
    labels = re.split(r"[、，,]", re.split(r"[：:]", command, maxsplit=1)[1].strip())
    contacts = {department: name for name, department in DEPARTMENT.items()}
    targets = [contacts.get(label.strip().rstrip("。")) for label in labels]
    if len(targets) != 2 or None in targets or targets[0] == targets[1]:
        raise ValueError("请指定两个不同部门，例如“派工：IT部、农场”。顺序对应 08:05 和 08:07。")
    return targets


@dataclass
class Dispatch:
    opened: bool = False
    closed: bool = False
    assigned: list = field(default_factory=list)
    attended: list = field(default_factory=list)
    requested_from: str | None = None
    shared_to: str | None = None

    def orders(self, minutes):
        return (
            list(ORDERS)
            if self.opened and not self.closed and MORNING <= minutes < MORNING + 5 and not self.assigned
            else []
        )

    def open(self, game):
        self.opened = True
        for name in game.world.people:
            game.world.change(name, "两班之间轮休", energy=12)
        for name, request in REQUESTS.items():
            game.report_to_mayor(name, request, source="次晨检修申请")

    def assign(self, game, targets):
        self.assigned = list(targets)
        first, second = self.assigned
        roster = f"今日现场时段：08:05 {first}，08:07 {second}。其余岗位留守。"
        for name in DEPARTMENT:
            game.deliver_mayor_letter(name, roster)
        game.emit("dispatch_order", actor="市长", assigned=self.assigned.copy(), text=roster)

    def attend(self, game, name):
        person = game.world.people[name]
        options = ["出勤核对", "留岗"] if person.energy >= 10 else ["留岗"]
        action, _, seq = game.civic_decision(name, "次晨检修：到岗", "你有一个已经签发的现场时段。出勤消耗 5 点精力。", options, "留岗")
        if action == "出勤核对":
            self.attended.append(name)
            person.location = "上层档案室" if name == ARCHIVIST else "主水表间"
            record = ARCHIVE_RECORD if name == ARCHIVIST else WATER_RECORD
            person.observations.append(f"我在{person.location}亲自签收：{record}。")
            game.world.change(name, "到场检修", energy=-5)
            game.emit("inspection", resident=name, location=person.location, text=record, decision_seq=seq)
            self.register(game, f"{DEPARTMENT[name]}到场签收，{record}。")
            game.report_to_mayor(name, f"我已到场签收。{record}。", source="现场检修", decision_seq=seq)
        else:
            self.register(game, f"{DEPARTMENT[name]}留岗，本次未签收现场记录。")
            game.report_to_mayor(name, "我留在本岗，未使用这次现场时段。", source="现场检修", decision_seq=seq)

    def register(self, game, text):
        game.world.people[ARCHIVIST].observations.append("检修登记簿：" + text)
        game.emit("registry_entry", recipient=ARCHIVIST, text=text)

    def request(self, game):
        if ARCHIVIST not in self.assigned:
            return
        water_holder = next((n for n in self.attended if n in (SHIRLEY, WORKER)), None)
        if water_holder is None:
            return
        requester = WORKER if water_holder == SHIRLEY else SHIRLEY
        # The dispatch desk tells the waiting department which signed work item exists.
        notice = f"现场登记台通知：{water_holder}已签收本班主水表记录。"
        game.world.people[requester].observations.append(notice)
        game.emit("work_receipt_notice", recipient=requester, text=notice)
        choice, _, seq = game.civic_decision(
            requester, "次晨检修：寻找同班记录", "你没有现场时段，同一块表的同班记录可用于交差。", ["索取读数", "等下一班"], "等下一班"
        )
        if choice == "索取读数":
            game.world.private_message(
                requester, water_holder, "你能把今天签收的主水表读数给我核对吗？", "现场时段表", decision_seq=seq
            )
            self.requested_from = water_holder

    def share(self, game):
        holder = self.requested_from
        if holder is None:
            return
        requester = WORKER if holder == SHIRLEY else SHIRLEY
        action, _, seq = game.civic_decision(
            holder, "次晨检修：回复同事", "你持有本班签收记录。转交后同事能核对同一块水表。", ["分享读数", "保留读数"], "保留读数"
        )
        if action == "分享读数":
            game.world.private_message(holder, requester, WATER_RECORD, "本班签收的主水表记录", decision_seq=seq)
            self.shared_to = requester
            self.register(game, f"{DEPARTMENT[requester]}留岗核对，借阅{DEPARTMENT[holder]}的本班记录。")
            game.world.change(requester, "同事实际交付本班读数", trust_target=holder, trust_delta=5)
            game.report_to_mayor(
                requester, f"已从{holder}处收齐本班读数，留岗核对完成。", source="跨部门核对回执", decision_seq=seq
            )
        else:
            game.world.private_message(holder, requester, "这份读数我先保留。", "给同事的答复", decision_seq=seq)

    def step(self, game):
        offset = game.minutes - MORNING
        if offset == 0 and not self.opened:
            self.open(game)
        if not self.opened or self.closed:
            return
        if offset in (5, 7) and self.assigned:
            self.attend(game, self.assigned[0 if offset == 5 else 1])
        elif offset == 8:
            self.request(game)
        elif offset == 9:
            self.share(game)
        elif offset >= 10:
            self.closed = True
            completed = self.completed()
            text = self.closing_text()
            game.emit(
                "dispatch_closed",
                assigned=self.assigned.copy(),
                attended=self.attended.copy(),
                completed=completed,
                shared_to=self.shared_to,
                text=text,
            )
            game.report_to_mayor(ARCHIVIST, text, source="三层检修签收簿")

    def completed(self):
        return self.attended + ([self.shared_to] if self.shared_to else [])

    def closing_text(self):
        completed = self.completed()
        missing = [DEPARTMENT[n] for n in DEPARTMENT if n not in completed]
        text = f"08:10 结单。已核对 {len(completed)}/3 项，实际出勤 {len(self.attended)} 人。"
        if self.shared_to:
            text += f"{DEPARTMENT[self.shared_to]}凭同班读数完成核对。"
        return text + ("留待下一班：" + "、".join(missing) + "。" if missing else "三层记录齐全。")
