"""Compare uninterrupted and restored worlds after each player operation using a deterministic test oracle."""
import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
import io
import json
from pathlib import Path
import random

from reader_report import ROOT
from bunker.tools.audit import verify
from bunker.simulation.checkpoint import restore_data, snapshot
from bunker.simulation.dispatch import END, MORNING
from bunker.simulation.game import Game
from bunker.simulation.handover import CLOSE_MINUTE
from bunker.tools.reenact import outcomes
from bunker.tools.replay import read_events


class RuleProbe:
    """Only for state equivalence. The outputs do not describe language-model behavior."""

    def __call__(self, messages):
        return "收到这份私信。"

    def sample_action(self, messages, seed):
        view = json.loads(messages[-1]["content"])
        options = view["可选行动"]
        value = int.from_bytes(sha256((str(seed) + messages[-1]["content"]).encode()).digest()[:4], "big")
        return "无效输出，测试回退" if value % 23 == 0 else options[value % len(options)]


def operation(game, rng):
    if game.minutes == 0:
        return rng.choice(["给雪莉：是我亲耳听到的；给农场值班员：同意张贴。", "给雪莉：是我亲耳听到的；给农场值班员：暂缓张贴。"])
    if CLOSE_MINUTE <= game.minutes < MORNING:
        return "下一天"
    if game.minutes == MORNING or game.minutes == END:
        return rng.choice(game.pending_orders()[:3])
    if game.council.votes:
        if game.council.proposal == "待联署":
            return "等候"
        available = game.council.orders(game.dispatch)
        return rng.choice(available) if available else None
    if game.world.question_pending and rng.random() < 0.7:
        return rng.choice(["给雪莉：你先回去值班。", "给雪莉：我记不清逐字原话。"])
    if rng.random() < 0.55:
        return "等候"
    return rng.choice(game.pending_orders() + ["给雪莉：这份记录是谁告诉你的？", "给晚班领班：收到，谢谢。"])


def act(game, command):
    if command == "等候":
        game.wait()
    else:
        game.turn(command)


def exercise(seed):
    rng = random.Random(seed)
    model = RuleProbe()
    tape = io.StringIO()
    game = Game(model, tape, decision_seed=seed)
    transitions = 0
    while transitions < 55:
        command = operation(game, rng)
        if command is None:
            break
        frozen = json.loads(json.dumps(snapshot(game), ensure_ascii=False))
        branch = Game(model, io.StringIO())
        restore_data(branch, frozen)
        original_offset = tape.tell()
        act(game, command)
        act(branch, command)
        rows = list(read_events(io.StringIO(tape.getvalue()[original_offset:])))
        other = list(read_events(io.StringIO(branch.log.getvalue())))
        inputs = lambda records: [
            (r["resident"], r["messages"]) for r in records if r["event"] in {"model_input", "action_input"}
        ]
        if (
            snapshot(game) != snapshot(branch)
            or inputs(rows) != inputs(other)
            or outcomes(rows) != outcomes(other)
        ):
            raise ValueError(f"种子 {seed}，{game.clock()}，操作 {command} 在读档后出现差异")
        transitions += 1
    if not game.council.votes:
        raise ValueError(f"种子 {seed} 未进入章节结局")
    records = list(read_events(io.StringIO(tape.getvalue())))
    audit = verify(records)
    if audit.errors:
        raise ValueError((seed, audit.errors))
    return dict(
        seed=seed,
        transitions=transitions,
        events=sorted({r["event"] for r in records}),
        choices=audit.choices,
        fallbacks=audit.fallbacks,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=50)
    parser.add_argument("--log-dir", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("至少一个种子")
    folder = args.log_dir / ("读档等价-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    counts = Counter()
    print(folder, flush=True)
    with (folder / "results.jsonl").open("x", buffering=1) as out:
        for seed in range(args.seeds):
            row = exercise(seed)
            counts.update(row["events"])
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"{args.seeds} 局通过，覆盖 {len(counts)} 种事件。")


if __name__ == "__main__":
    main()
