"""Replay public council minutes, grant a petition, and verify any resulting pilot roster."""
import argparse
from datetime import datetime
import json
from pathlib import Path
from shutil import copyfile

from reader_report import ROOT
from bunker.tools.audit import verify
from bunker.simulation.council import HEARINGS, WITH_REPORT
from bunker.agents.inference import load_responder
from bunker.simulation.petition import WINDOW
from bunker.tools.reenact import reenact
from bunker.tools.replay import read_events


def play_branch(model, source, dest, order):
    with source.open() as stream:
        previous = list(read_events(stream))
    game, _ = reenact(previous)
    copyfile(source, dest)
    with dest.open("a") as stream:
        game.log, game.respond, game.seq = stream, model, previous[-1]["seq"]
        game.turn(order)
        if game.council.proposal == "待联署" or game.petition.pending:
            game.wait()
    with dest.open() as stream:
        rows = list(read_events(stream))
    assert not verify(rows).errors and not any(r["event"] == "model_error" for r in rows)
    reenact(rows)
    return game


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("council_pairs", type=Path)
    parser.add_argument("--count", type=int, default=48)
    parser.add_argument("--log-dir", type=Path, default=ROOT / "runs")
    parser.add_argument("--window",action="store_true",help="在两种邀请之后分别试验联名收件")
    args = parser.parse_args()
    pairs = [json.loads(line) for line in (args.council_pairs / "pairs.jsonl").read_text().splitlines()]
    if not 0 < args.count <= len(pairs):
        parser.error("已有的配对局数不足")
    out = args.log_dir / (("联名窗口-" if args.window else "协调席-") + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    out.mkdir(parents=True)
    model = load_responder()
    print(out, flush=True)
    with (out / "results.jsonl").open("x", buffering=1) as results:
        for pair in pairs[: args.count]:
            seed = pair["seed"]
            for invitation, trial in pair["arms"].items():
                if not args.window and invitation != WITH_REPORT:
                    continue
                votes = trial["votes"]
                source = args.council_pairs / trial["file"]
                if args.window:
                    order = WINDOW if votes.get("雪莉") == "要求协调" else None
                    record = dict(seed=seed, invitation=invitation, window=bool(order), asked=False, filed=False)
                else:
                    order = next((label for label,name in HEARINGS.items() if votes.get(name) == "要求协调"),None)
                    record = dict(seed=seed,before=votes,order=order,proposal="",signers=[])
                if order:
                    dest = out / (f"{seed}-{invitation[3:]}.jsonl" if args.window else f"{seed}.jsonl")
                    game = play_branch(model,source,dest,order)
                    if args.window:
                        record.update(asked=game.petition.asked, filed=game.petition.filed)
                    else:
                        record.update(proposal=game.council.proposal,signers=game.council.pilot_signers)
                    record["file"] = dest.name
                results.write(json.dumps(record,ensure_ascii=False)+"\n")



if __name__ == "__main__":
    main()
