"""Probe sensitivity to menu order at a frozen decision, without executing any deliveries."""
import argparse
from datetime import datetime
from itertools import permutations
import json
from pathlib import Path

from reader_report import ROOT
from bunker.agents.inference import action_text, load_responder
from bunker.tools.replay import read_events
from bunker.simulation.world import READER


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path,default=ROOT/"runs")
    args=parser.parse_args()
    root=args.log_dir/("选项顺序-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    root.mkdir(parents=True)
    model=load_responder()
    print(root,flush=True)
    with (root/"results.jsonl").open("x",buffering=1) as out:
        for case in ("上报","私下回信"):
            with (ROOT/"examples"/"领班来信"/f"{case}.jsonl").open() as f:
                source=next(r for r in read_events(f) if r['event']=='action_input' and r['resident']==READER)
            system,user=source["messages"]
            view=json.loads(user["content"])
            options=view["可选行动"]
            for ordering in permutations(options):
                shuffled={**view,"可选行动":list(ordering)}
                messages=[system,{"role":"user","content":json.dumps(shuffled,ensure_ascii=False)}]
                raw=model(messages)
                selected=action_text(raw)
                row=dict(case=case,trust=view["属性"]["信任"]["雪莉"],options=ordering,raw=raw,valid=selected in options)
                out.write(json.dumps(row,ensure_ascii=False)+"\n")
                print(row,flush=True)


if __name__=="__main__":
    main()
