"""Verify the per-game raw logs of a finite overnight endurance run and terminal playthroughs."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path

from episodes import POLICIES
from bunker.tools.audit import verify
from bunker.tools.reenact import reenact
from bunker.tools.replay import read_events
from bunker.simulation.world import DEFAULT_PROFILES


def rows(path):
    with path.open(encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def require(condition, description):
    if not condition:
        raise ValueError(description)


def read_game(path):
    with path.open(encoding="utf-8") as source:
        trace = list(read_events(source))
    audit = verify(trace)
    require(not audit.errors and not audit.limits, f"{path}: {audit.errors + audit.limits}")
    require(not any(r["event"] == "model_error" for r in trace), f"{path}: 有推理异常")
    return trace, audit


def check(soak, terminal, complete=False):
    samples = rows(soak / "results.jsonl")
    rounds = rows(terminal / "results.jsonl")
    require(samples and rounds, "还没有完整的耐久和终端记录")
    groups = defaultdict(set)
    decisions = 0
    soak_outcomes = 0
    reconstructed_starts = 0
    for sample in samples:
        trace, audit = read_game(soak / sample["file"])
        _, stats = reenact(trace, legacy_profile=DEFAULT_PROFILES)
        soak_outcomes += stats["outcomes"]
        reconstructed_starts += not any(r["event"] == "world_start" for r in trace)
        result = next(r for r in trace if r["event"] == "dispatch_closed")
        require(
            sample["completed"] == result["completed"] and sample["attended"] == result["attended"],
            f"{sample['file']}: 汇总与签收簿不符",
        )
        require(
            sample["choices"] == audit.choices and sample["fallbacks"] == audit.fallbacks,
            f"{sample['file']}: 模型决策计数不符",
        )
        seed, policy = sample["seed"], sample["policy"]
        require(policy not in groups[seed] and policy in POLICIES, "重复或未知的配对条件")
        groups[seed].add(policy)
        decisions += audit.choices
    full = sum(policies == set(POLICIES) for policies in groups.values())
    outcomes = 0
    terminal_seeds = set()
    for row in rounds:
        seed = row["seed"]
        require(seed not in terminal_seeds, "终端种子重复")
        terminal_seeds.add(seed)
        total = 0
        for part in ("开局", "续局"):
            (tracefile,) = (terminal / str(seed) / part).glob("*.jsonl")
            trace, _ = read_game(tracefile)
            _, stats = reenact(trace)
            total += stats["outcomes"]
        require(total == row["counted_actions"], f"终端 {seed} 重演结果数不符")
        outcomes += total
    markers = {}
    for root in (soak, terminal):
        done = root / "complete.json"
        if done.exists():
            markers[root.name] = json.loads(done.read_text())
        elif complete:
            raise ValueError(f"{root} 尚未结束")
    if complete:
        require(full == len(groups) == markers[soak.name]["groups"], "缺少完整三局对照")
        require(len(rounds) == markers[terminal.name]["games"], "终端验收局数不符")
    return dict(
        verified_at=datetime.now().astimezone().isoformat(timespec="seconds"),
        soak_games=len(samples),
        matched_groups=full,
        replayed_soak_outcomes=soak_outcomes,
        starts_using_external_profile=reconstructed_starts,
        external_profile_sha256=sha256(DEFAULT_PROFILES.read_bytes()).hexdigest(),
        choices=decisions,
        fallback=sum(r["fallbacks"] for r in samples),
        first=samples[0]["at"],
        last=samples[-1]["at"],
        mlx_active_bytes=sorted({r["mlx_active_bytes"] for r in samples}),
        max_rss_bytes=max(r["max_rss"] for r in samples),
        terminal_games=len(rounds),
        replayed_terminal_outcomes=outcomes,
        petition_outcomes=dict(Counter(r["petition"] for r in rounds if r.get("petition"))),
        hearing_results=dict(Counter(r["proposal"] or "未提出申请" for r in rounds)),
        completed=markers,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("soak", type=Path)
    parser.add_argument("terminal", type=Path)
    parser.add_argument("--complete", action="store_true", help="两批都必须有完成标记")
    parser.add_argument("--write", type=Path)
    args = parser.parse_args()
    try:
        data = check(args.soak, args.terminal, args.complete)
    except (ValueError, KeyError, OSError, StopIteration) as error:
        parser.exit(2, f"验收失败：{error}\n")
    text = json.dumps(data, ensure_ascii=False, indent=2)
    if args.write:
        args.write.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
