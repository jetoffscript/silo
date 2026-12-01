"""Compare casts without changing the mayor's policy, map, or world seed."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker.pixel.campaign import Campaign


def run(seed, profiles, policy, opening='routine'):
    game = Campaign(seed, opening=opening, profiles=profiles, map_version=3)
    cast = {n: {k: p[k] for k in ("energy", "concern")} | {"trust": dict(p["trust"])}
            for n, p in game.people.items()}
    while not game.data["outcome"]:
        if policy != "observe":
            game.act(dict(type="order", id=policy))
        game.act(dict(type="advance", target="day"))
    events = game.data["log"]
    return {
        "day":game.day, "outcome":game.data["outcome"], "cast":cast,
        "peer": [(e["day"],e["time"],e["from"],e["to"],e["text"]) for e in events
                 if e["from"] in cast and e["to"] in cast and e["kind"] in ("letter","talk")],
        "handover": game.data["handovers"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--count", type=int, default=32)
    parser.add_argument("--opening", choices=("seed", "routine", "rupture", "oldworks"), default="routine")
    args = parser.parse_args()
    args.folder.mkdir(parents=True, exist_ok=False)
    with (args.folder/"summary.jsonl").open("x", encoding="utf-8", buffering=1) as out:
        for policy in ("observe","one","extend"):
            examples = set()
            for seed in range(args.count):
                classic, varied = (run(seed, p, policy, args.opening) for p in ("classic","varied"))
                outcome = (classic["outcome"]["won"], varied["outcome"]["won"])
                first_delta = None
                def exchanges(row):
                    return {(d,t,s,r,msg) for d,t,s,r,msg in row["peer"]}
                diff = sorted(exchanges(classic) ^ exchanges(varied))
                if diff:
                    first_delta = diff[0]
                result = dict(policy=policy,seed=seed,opening=args.opening,ends=[classic["day"],varied["day"]],
                              wins=outcome,firstDifferentExchange=first_delta,
                              speakers=[len(Counter(e[2] for e in r["peer"])) for r in (classic,varied)])
                print(json.dumps(result, ensure_ascii=False), file=out)
                if outcome not in examples:
                    examples.add(outcome)
                    (args.folder/f"{policy}-{seed}.json").write_text(json.dumps(
                        dict(classic=classic,varied=varied),ensure_ascii=False,indent=2))
if __name__ == "__main__":
    main()
