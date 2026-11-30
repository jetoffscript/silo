"""Fork the same completed duty roster and compare two invitations to a council."""
import argparse
from datetime import datetime
import json
from pathlib import Path
from shutil import copyfile

from episodes import POLICIES, ROOT, episode
from bunker.tools.audit import verify
from bunker.simulation.checkpoint import restore
from bunker.simulation.council import INVITE_ONLY, WITH_REPORT
from bunker.simulation.game import Game
from bunker.agents.inference import load_responder
from bunker.tools.reenact import reenact
from bunker.tools.replay import read_events


def branch(model, base, order, path):
    copyfile(base, path)
    with path.open() as source:
        previous_seq = list(read_events(source))[-1]["seq"]
    with path.open("a") as log:
        game = Game(model, log)
        restore(game, base.with_suffix(".save.json"))
        game.seq = previous_seq
        game.turn(order)
    with path.open() as source:
        rows = list(read_events(source))
    checked = verify(rows)
    if checked.errors:
        raise ValueError(checked.errors)
    reenact(rows)
    choices = [r for r in rows if r.get("occasion") == "三层议事"]
    assert len(choices) == 3 and not any(r["event"] == "model_error" for r in rows)
    return dict(
        votes=game.council.votes,
        fallbacks=sum(r["fallback"] for r in choices),
        seeds=[r["seed"] for r in choices],
        file=path.name,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=16)
    parser.add_argument("--first-seed", type=int, default=2000)
    parser.add_argument("--log-dir", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("至少一组")
    folder = args.log_dir / ("议事配对-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    print(folder, flush=True)
    model = load_responder()
    policies = list(POLICIES)
    with (folder / "pairs.jsonl").open("x", buffering=1) as results:
        for i in range(args.seeds):
            seed = args.first_seed + i
            policy = policies[i % len(policies)]
            base = folder / f"{seed}-议事前.jsonl"
            episode(model, seed, policy, base, keep_save=True)
            arms = {
                order: branch(model, base, order, folder / f"{seed}-{order[3:]}.jsonl")
                for order in (WITH_REPORT, INVITE_ONLY)
            }
            assert arms[WITH_REPORT]["seeds"] == arms[INVITE_ONLY]["seeds"]
            results.write(json.dumps(dict(seed=seed, policy=policy, arms=arms), ensure_ascii=False) + "\n")
            if (i + 1) % 8 == 0:
                print(f"已完成 {i+1} 组及双分支重演。", flush=True)


if __name__ == "__main__":
    main()
