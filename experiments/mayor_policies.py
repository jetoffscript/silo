"""Compare four policies from the opening office, counting who actually receives each message."""
import argparse
from datetime import datetime
from itertools import product
import json
from pathlib import Path

from episodes import ROOT, advance
from bunker.tools.audit import verify
from bunker.simulation.game import Game
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder
from bunker.tools.reenact import reenact
from bunker.tools.replay import read_events
from bunker.simulation.world import READER, SHIRLEY


def run(model, profile, seed, post, answer, path):
    with path.open("x",encoding="utf-8") as log:
        game = Game(model, log, profile, decision_seed=seed)
        game.record_start(MODEL_ID, MODEL_REVISION)
        game.turn("给雪莉：是我亲耳听到的；给农场值班员："+post+"。")
        advance(game,7)
        asked = game.world.question_pending
        if asked:
            game.turn("给雪莉："+answer+"。")
        advance(game,12)
    with path.open() as source:
        records=list(read_events(source))
    audit=verify(records)
    if audit.errors or any(r["event"]=="model_error" for r in records):
        raise ValueError((path,audit.errors))
    reenact(records)
    private=any(r["event"]=="resident_message" and r.get("source")=="雪莉自己的疑问" for r in records)
    reports=[r for r in records if r["event"]=="world_report" and r.get("source")=="雪莉给晚班领班的私信"]
    assert not reports or private
    return dict(seed=seed,posting=post,answer=answer,posted=game.world.posted,board_reader=READER in game.world.seen,
                heard=SHIRLEY in game.world.heard_from,copy=game.world.copy_delivered,asked=asked,
                inquiry=private,reported=bool(reports),trust_mayor=game.world.people[SHIRLEY].trust["市长"],
                file=path.name)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds",type=int,default=32)
    parser.add_argument("--first-seed",type=int,default=6000)
    parser.add_argument("--log-dir",type=Path,default=ROOT/"runs")
    args=parser.parse_args()
    if args.seeds<1:
        parser.error("至少一个种子")
    folder=args.log_dir/("市长政策-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    print(folder,flush=True)
    profile=ROOT/"examples"/"领班来信"/"低信任.json"
    model=load_responder()
    with (folder/"results.jsonl").open("x",buffering=1) as index:
        for seed in range(args.first_seed,args.first_seed+args.seeds):
            for post,answer in product(("同意张贴","暂缓张贴"),("我记不清逐字原话","你先回去值班")):
                path=folder/f"{seed}-{post}-{answer}.jsonl"
                result=run(model,profile,seed,post,answer,path)
                index.write(json.dumps(result,ensure_ascii=False)+"\n")
            if (seed-args.first_seed+1)%16==0:
                print(f"完成 {seed-args.first_seed+1} 组。",flush=True)


if __name__=="__main__":
    main()
