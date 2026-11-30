"""A two-minute filing window. Residents see their own correspondence; the mayor sees filings."""
from dataclasses import dataclass
from typing import Optional

from bunker.simulation.world import ARCHIVIST, SHIRLEY, WORKER

WINDOW = "议事：留两分钟收联名意见"
INQUIRY = "我在刚才的议事中申请了协调。你愿意和我一起署名，请市长听取机械部和农场的意见吗？"
FORM = "联名意见书：机械部雪莉、农场值班员共同请求市长听取两个部门的意见，再决定下一班如何值班。"

AGREED = "我已署名递交联名意见书。"
DECLINED = "这次我先不联名。"
EMPTY_RECORD = "联名收件截止，未收到具名意见书。"
FILED_RECORD = "收件登记：收到一份具名意见书。"


def inquiry_delivered(shirley_notes, farm_notes):
    return f"我给{WORKER}发出私信：{INQUIRY}" in shirley_notes and f"{SHIRLEY}给我的私信：{INQUIRY}" in farm_notes


@dataclass
class Petition:
    due: Optional[int] = None
    asked: bool = False
    closed: bool = False
    filed: bool = False

    @property
    def pending(self):
        return self.due is not None and not self.closed

    def eligible(self, council):
        return self.due is None and not council.petitioner and council.votes.get(SHIRLEY) == "要求协调"

    def open(self, game):
        self.due = game.minutes + 2
        text = f"办公室将在{game.clock(2)}截止接收联名意见。机械部和农场可以自行商量，也可以照常值班。"
        for name in (SHIRLEY, WORKER, ARCHIVIST):
            game.deliver_mayor_letter(name, text)
        game.emit("petition_opened", actor="市长", deadline=game.clock(2))

    def step(self, game):
        if not self.pending:
            return
        if game.minutes < self.due:
            if game.minutes != self.due - 1:
                return
            action, _, seq = game.civic_decision(
                SHIRLEY,
                "是否征询同事联名",
                "你已在议事时提出协调申请。可以私下询问农场是否共同署名，也可以保留个人意见，继续本岗。",
                ["私下征询农场", "继续值班"],
                "继续值班",
            )
            if action == "私下征询农场":
                self.asked = True
                game.world.private_message(SHIRLEY, WORKER, INQUIRY, "联名征询", decision_seq=seq)
            return
        if self.asked:
            action, _, seq = game.civic_decision(
                WORKER, "回复同事的联名征询", "雪莉已私下来信。签署将把你们两人的共同意见交给市长，婉拒只答复雪莉本人。", ["签署联名意见", "婉拒联名"], "婉拒联名",
            )
            if action == "签署联名意见":
                self.filed = True
                game.world.private_message(WORKER, SHIRLEY, AGREED, "联名回执", decision_seq=seq)
                game.report_to_mayor(WORKER, FORM, source="两层联名意见书", decision_seq=seq)
            else:
                game.world.private_message(WORKER, SHIRLEY, DECLINED, "联名回执", decision_seq=seq)
        self.closed = True
        entry = FILED_RECORD if self.filed else EMPTY_RECORD
        game.world.people[ARCHIVIST].observations.append(entry)
        game.emit("registry_entry", recipient=ARCHIVIST, text=entry)
        game.emit("petition_closed", filed=self.filed)
        if not self.filed:
            game.report_to_mayor(ARCHIVIST, entry, source="联名窗口登记簿")
