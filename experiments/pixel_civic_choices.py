"""Compare a free text pick to a rotated finite ballot for the same petition and envelope."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bunker.pixel.campaign import Campaign
from bunker.pixel.server import Residents


def before_vote(seed):
    g=Campaign(seed,opening='routine',map_version=3)
    while (g.day,g.hour) != (3,14):
        if g.hour==8:g.act(dict(type='order',id='extend'))
        g._step()
    return g.dump()


def main():
    args=argparse.ArgumentParser()
    args.add_argument('output',type=Path)
    args.add_argument('--seeds',type=int,default=16)
    opt=args.parse_args()
    model=Residents()
    counts=Counter()
    with opt.output.open('x',encoding='utf-8',buffering=1) as out:
        for seed in range(opt.seeds):
            saved=before_vote(seed)
            for who in ('季师傅','阿岚','顾言'):
                for method in ('unconstrained','finite'):
                    log=[]
                    def choose(messages,s):
                        model_call=model.menu_choice if method=='finite' else model.delegation_choice
                        raw=model_call(messages,s)
                        log.append(dict(messages=messages,seed=s,raw=raw))
                        return raw
                    g=Campaign.restore(saved)
                    g.decider=choose
                    g.act(dict(type='letter',to=who,text=f'{who}，我答应你今天补休。'))
                    g._step()
                    e=next(e for e in g.data['log'] if e.get('civicChoice') and e['from']==who)
                    counts[(method,e['backend'],e['civicChoice'])]+=1
                    print(json.dumps(dict(seed=seed,who=who,method=method,decision=e,calls=log),ensure_ascii=False,separators=(',',':')),file=out)
    for k,v in counts.items():print(*k,v)


if __name__=='__main__':main()
