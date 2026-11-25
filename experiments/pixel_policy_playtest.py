"""Explore varied mayor decisions through ordinary actions. Failures print a reproducible seed."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pixel_campaign import Campaign
from pixel_life_audit import check_routes


def check_evidence(state, previous_ids):
    events = state['events']
    ids = {e['id'] for e in events}
    if not previous_ids <= ids or len(ids) != len(events):
        raise AssertionError('记录丢失或重复')
    for e in events:
        if e['id'] in previous_ids:
            continue
        if e.get('because') and e['because'] not in ids:
            raise AssertionError(f'没有原件的因果记录 {e}')
        if e.get('duringWalk'):
            p,q = e['positions']
            if p['floor'] != q['floor'] or abs(p['x']-q['x']) + abs(p['y']-q['y']) > 1:
                raise AssertionError(f'隔空交谈 {e}')
    return ids


def play(seed,variant):
    rng = random.Random(f'{seed}:{variant}')
    game = Campaign(seed)
    state = game.snapshot()
    ids = set()
    commands = []
    while not state['outcome']:
        if state['orders'] and rng.random()<.4:
            action = dict(type='order',id=rng.choice(state['orders'])['id'])
            commands.append(action)
            game.act(action)
        if rng.random()<.12:
            action = dict(type='letter',to=rng.choice(state['people'])['name'],text=rng.choice([
                '接下来你打算做什么？','你亲眼见到什么？','明天给你补休。']))
            commands.append(action)
            game.act(action)
        action = dict(type='advance',target='step')
        commands.append(action)
        state = game.act(action)
        check_routes(state)
        ids = check_evidence(state, ids)
        if rng.random()<.03:
            copy = Campaign.restore(json.loads(json.dumps(game.dump(),ensure_ascii=False)))
            if copy.snapshot()!=state:
                raise AssertionError('读取现场时世界改变')
            game = copy
    if state['outcome']['won'] and (state['day'],state['time'])!=(10,'18:00'):
        raise AssertionError('提前判定市长获胜')
    return state['day'],state['outcome']['won'],len(commands)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--first',type=int,default=0)
    parser.add_argument('--count',type=int,default=48)
    parser.add_argument('--variant',type=int,default=0)
    args=parser.parse_args()
    totals=Counter()
    for seed in range(args.first,args.first+args.count):
        try:
            day,won,n=play(seed,args.variant)
        except Exception:
            print(f'请复现 --first {seed} --count 1 --variant {args.variant}',flush=True)
            raise
        totals['守住' if won else '失控']+=1
        totals['动作数']+=n
        if (seed-args.first+1)%20==0:
            print(seed,dict(totals),flush=True)
    print(dict(totals),flush=True)
