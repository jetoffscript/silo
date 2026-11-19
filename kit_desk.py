"""第二班交接台的一张器材单。只有在台连续核对才产生签字。"""
from dataclasses import dataclass
from night import DESK

CHECK = "核对器材交接单"
MINUTES = 3
WINDOW = 5
RECEIPT = "第二班器材交接回执。"


@dataclass
class KitSlip:
    posted: int
    worker: str = ""
    start: int = -1
    signed: bool = False

    @property
    def due(self):
        return self.posted + WINDOW

    def available(self, now):
        return not self.worker and self.posted <= now <= self.due - MINUTES

    def observe(self, game):
        now = game.minutes
        if self.signed:
            return f"器材交接单已由{self.worker}签字。"
        if self.worker:
            return f"{self.worker}正在台上核对器材交接单，预计{game.clock(self.start+MINUTES-now)}签字。"
        if not self.available(now):
            return "器材交接单未签，本轮所剩时间已不足三分钟。"
        return (f"台上有一张未领的巡检器材交接单，要逐项核对领用栏和归还栏，"
                f"连续三分钟后签字。现在接手预计{game.clock(MINUTES)}办完，{game.clock(self.due-now)}收单。"
                "现在离岗，这张单要等其他在台的巡检承办人接手；无人办理就会缺签。")

    def begin(self, game, name, seq):
        if not self.available(game.minutes) or game.world.people[name].location != DESK:
            raise ValueError("必须在交接台、有足够工时且器材单待领时开工。")
        self.worker, self.start = name, game.minutes
        text = self.start_record(game)
        game.world.people[name].observations.append(text)
        game.emit("kit_start", resident=name, location=DESK, text=text, decision_seq=seq)

    def start_record(self, game):
        stamp = game.clock(self.start - game.minutes)
        return f"{stamp}，{self.worker}在{DESK}开始核对器材交接单。"

    def receipt(self, game):
        result = self.signature(game) if self.signed else "无人完成核对，器材交接单未签，移交下一班。"
        return RECEIPT + result

    def signature(self, game):
        stamp = game.clock(self.start + MINUTES - game.minutes)
        return f"{stamp}，{self.worker}在{DESK}核对器材交接单满三分钟，已签字。"

    def settle(self, game):
        if self.worker and not self.signed:
            person = game.world.people[self.worker]
            if person.location != DESK:
                game.emit("kit_interrupted", resident=self.worker, text="离开交接台，本次核对中断，器材单重新待领。")
                self.worker, self.start = "", -1
            elif game.minutes == self.start + MINUTES:
                self.signed = True
                text = self.signature(game)
                person.observations.append(text)
                game.world.change(self.worker, "完成器材交接核对", energy=-2)
                game.emit("kit_signed", resident=self.worker, location=DESK, minutes_worked=MINUTES, text=text)
        if game.minutes == self.due:
            game.term.register(game, "器材交接回执", self.receipt(game), [])
