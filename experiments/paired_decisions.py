"""Matched local-model games. Each seed gets a complete pair, including non-reports."""
import argparse
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
from reader_report import ROOT, run_case
from bunker.cli import load_responder
from bunker.simulation.world import DEFAULT_PROFILES, READER, SHIRLEY


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=24)
    parser.add_argument("--first-seed", type=int, default=0)
    parser.add_argument("--log-dir", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("种子数至少为 1")
    folder = args.log_dir / ("配对采样-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    initial = json.loads(DEFAULT_PROFILES.read_text())
    respond = load_responder()
    print(folder, flush=True)
    with (folder / "pairs.jsonl").open("x", buffering=1) as out:
        for seed in range(args.first_seed,args.first_seed+args.seeds):
            pair = {}
            for trust in (85, 15):
                profile = deepcopy(initial)
                profile[READER]["信任"][SHIRLEY] = trust
                pair[str(trust)] = run_case(respond, folder / f"{seed:03d}-{trust}", profile, seed)
            row = json.dumps({"seed": seed, "arms": pair}, ensure_ascii=False)
            print(row, flush=True)
            out.write(row + "\n")


if __name__ == "__main__":
    main()
