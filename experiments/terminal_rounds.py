"""Run the real text terminal through two days, save it, reopen it, and check delivery traces."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

from reader_report import ROOT
from bunker.simulation.petition import WINDOW
from bunker.tools.audit import verify
from bunker.tools.reenact import reenact
from bunker.tools.replay import read_events


def terminal(folder, options, commands):
    if not (folder / "终端.txt").is_file():
        if folder.exists():
            folder.rename(folder.with_name(folder.name + "-未完成-" + datetime.now().strftime("%H%M%S%f")))
        folder.mkdir()
        command = [sys.executable, str(ROOT / "silo.py"), "--log-dir", str(folder), *options]
        run = subprocess.run(
            command,
            input="\n".join([*commands, "q", ""]),
            text=True,
            cwd=ROOT,
            capture_output=True,
            timeout=240,
        )
        (folder / "终端.txt").write_text(run.stdout + run.stderr)
        if run.returncode:
            raise RuntimeError(f"终端异常退出 {run.returncode}，见 {folder}/终端.txt")
    (log,) = folder.glob("*.jsonl")
    with log.open() as source:
        rows = list(read_events(source))
    result = verify(rows)
    if result.errors or any(r["event"] in ("model_error", "rejected") for r in rows):
        raise ValueError(f"{folder} 有异常事件 {result.errors}")
    replayed, metrics = reenact(rows)
    return rows, replayed, metrics


def round_trip(folder, seed):
    begin = time.monotonic()
    policy = seed % 3
    first = "同意张贴。" if policy else "暂缓张贴。"
    form = "联合交班：先征求签字" if policy == 1 else "联合交班：附上署名问答"
    assignment = "派工：农场、IT部" if policy == 2 else "派工：IT部、机械部"
    council = "议事：仅发邀请" if policy == 1 else "议事：附检修结单"
    folder.mkdir(exist_ok=True)
    orders = [
        "收件箱",
        "预览 给农场值班员：" + first,
        "给雪莉：是我亲耳听到的；给农场值班员：" + first,
        "等到交班结束",
        "给雪莉：你先回去值班。",
        "等候",
        "下一项日程",
        form,
        "下一项日程",
        "下一天",
        "办事",
        assignment,
        *["下一项日程"] * 5,
        council,
        "存档",
        "q",
    ]
    before, game, metrics = terminal(folder / "开局", ["--decision-seed", str(seed)], orders)
    if len(game.council.votes) != 3 or not game.dispatch.closed:
        raise ValueError("终端没有抵达三层具名议事结果")
    (saved,) = (folder / "开局").glob("*.save.json")
    # Use only the signed public minutes when deciding whether to ask for a hearing.
    minutes = next(
        r["text"] for r in before if r["event"] == "world_report" and r.get("source") == "具名议事纪要"
    )
    dept = next((n for n in ("机械部", "农场", "IT部") if n + "要求协调" in minutes), None)
    orders = [f"协调：{dept}", "等候", "复盘"] if dept else ["复盘"]
    consult = dept == "机械部" and seed % 2 == 1
    if consult:
        orders = [WINDOW, "等到来信", *orders]
    after, branch, continued = terminal(folder / "续局", ["--load", str(saved)], orders)
    if consult and not branch.petition.closed:
        raise ValueError("市长开放的联名窗口没有结案")
    if dept and branch.council.proposal not in ("已结案", "已撤回"):
        raise ValueError("受理的协调申请没有结案")
    trace = before + after
    return dict(
        seed=seed,
        at=datetime.now().astimezone().isoformat(timespec="seconds"),
        minutes=minutes,
        policy=policy,
        hearing=dept,
        proposal=branch.council.proposal,
        pilot=branch.council.pilot_signers,
        petition=("已联名" if branch.petition.filed else "未递交") if consult else None,
        counted_actions=metrics["outcomes"] + continued["outcomes"],
        menus=sum(r["event"] == "menu" for r in trace),
        model_choices=sum(r["event"] == "resident_decision" and "raw" in r for r in trace),
        elapsed=round(time.monotonic() - begin, 2),
        code={
            f.name: sha256(f.read_bytes()).hexdigest()
            for f in ROOT.glob("*.py")
            if not f.name.startswith("test_")
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-seed", type=int, default=8000)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--interval", type=float, default=0, help="两次验收开始之间的秒数")
    parser.add_argument("--log-dir", type=Path, default=ROOT / "runs")
    parser.add_argument("--resume", type=Path, help="从同一次验收最近的完整终端记录继续")
    parser.add_argument("--worker-dir", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker_dir is not None:
        print(json.dumps(round_trip(args.worker_dir, args.first_seed), ensure_ascii=False))
        return
    if args.interval < 0 or args.count < 1:
        parser.error("轮数须为正，间隔不能为负")
    root = args.resume or args.log_dir / ("终端全程-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    root.mkdir(parents=True, exist_ok=bool(args.resume))
    index = root / "results.jsonl"
    done = [json.loads(line) for line in index.read_text().splitlines()] if index.exists() else []
    if [r["seed"] for r in done] != list(range(args.first_seed, args.first_seed + len(done))):
        parser.error("验收目录的已完成种子与起始种子不符")
    origin = datetime.fromisoformat(done[0]["at"]).timestamp() - done[0]["elapsed"] if done else time.time()
    print(root, flush=True)
    with index.open("a", buffering=1) as out:
        for i in range(len(done), args.count):
            time.sleep(max(0, origin + i * args.interval - time.time()))
            seed = args.first_seed + i
            # Each round imports the same current rules for both the terminal and the verifier.
            process = subprocess.run(
                [
                    sys.executable,
                    __file__,
                    "--worker-dir",
                    str(root / str(seed)),
                    "--first-seed",
                    str(seed),
                ],
                text=True,
                stdout=subprocess.PIPE,
                check=True,
            )
            row = json.loads(process.stdout)
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(seed, row["proposal"] or "首次议事结案", row["elapsed"], flush=True)
    (root / "complete.json").write_text(
        json.dumps({"games": args.count, "finished": datetime.now().astimezone().isoformat()})
    )


if __name__ == "__main__":
    main()
