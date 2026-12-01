"""Count how different residents handle the same lower-floor date reminder across seeds."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker.pixel.campaign import Campaign


def trace(seed, profiles):
    game = Campaign(seed, opening="photo", map_version=3, profiles=profiles)
    game.act(dict(type="order", id="photo/archive"))
    game.act(dict(type="advance", target="shift"))
    game.act(dict(type="order", id="photo/post"))
    common = game.dump()
    outcomes = {}
    for branch in ("control", "notice"):
        game = Campaign.restore(common)
        reminder = None
        if branch == "notice":
            reminder = game.act(dict(type="notice", text="请留意回执缺了拍摄年月", postedAt="下层换班板"))["board"][-1]
        game.act(dict(type="advance", target="shift"))
        events = game.data["log"]
        outcomes[branch] = dict(
            readers=[n for n, p in game.people.items() if reminder and reminder["id"] in p["heard"]],
            relays=[(e["from"], e["to"]) for e in events if e.get("dateQuestion") and e["kind"] == "talk"],
            questions=[(e["from"], e["to"]) for e in events if e.get("dateQuestion") and e.get("photo") == "enquiry"],
            plans={n: assessment["plan"] for n, assessment in game.data["photo"]["assessments"].items()},
        )
    return dict(seed=seed, profiles=profiles, **outcomes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=32)
    parser.add_argument("--profiles", choices=["classic","varied"], default="classic")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rows = [trace(seed, args.profiles) for seed in range(args.seeds)]
    if args.output:
        args.output.write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    plans = Counter(row["notice"]["plans"][name] for row in rows for name in row["notice"]["readers"])
    changed = sum(row["notice"]["plans"].get(name) != row["control"]["plans"].get(name)
                  for row in rows for name in row["notice"]["readers"])
    print(len(rows), "局，各读者最终打算", plans, "与对照不同", changed)
    print("发生转述的局数", sum(bool(row["notice"]["relays"]) for row in rows),
          "实际询问", sum(len(row["notice"]["questions"]) for row in rows))
