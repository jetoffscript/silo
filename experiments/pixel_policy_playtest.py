"""Explore varied mayor decisions through ordinary actions. Failures print a reproducible seed."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker.pixel.campaign import Campaign
from pixel_life_audit import check_routes
from bunker.pixel.space import CONTROL_MAP_VERSION


def check_evidence(state, previous_ids):
    events = state['events']
    ids = {e['id'] for e in events}
    if not previous_ids <= ids or len(ids) != len(events):
        raise AssertionError('记录丢失或重复')
    by_id = {e['id']: e for e in events}
    for e in events:
        if e['id'] in previous_ids:
            continue
        if e.get('because') and e['because'] not in ids:
            raise AssertionError(f'没有原件的因果记录 {e}')
        if e.get('because'):
            parent = by_id[e['because']]
            if int(parent['id'][1:]) >= int(e['id'][1:]) or (parent['day'],parent['time']) > (e['day'],e['time']):
                raise AssertionError(f"先知道了将来的记录 {parent} → {e}")
        if e.get('duringWalk'):
            p,q = e['positions']
            if p['floor'] != q['floor'] or abs(p['x']-q['x']) + abs(p['y']-q['y']) > 1:
                raise AssertionError(f'隔空交谈 {e}')
    return ids


def play(seed,variant,map_version=CONTROL_MAP_VERSION, social=False, profiles="classic"):
    rng = random.Random(f'{seed}:{variant}')
    game = Campaign(seed, map_version=map_version, profiles=profiles)
    state = game.snapshot()
    ids = set()
    commands = []
    while not state['outcome']:
        if state['orders'] and rng.random()<.4:
            action = dict(type='order',id=rng.choice(state['orders'])['id'])
            commands.append(action)
            game.act(action)
        if social and state['time'] == '08:00' and state['day'] < 10 and rng.random() < .5:
            room = rng.choice(['中层食堂','上层资料室','下层工具间'])
            floor = rng.choice(['下层换班板','中层换班板','上层换班板','三层换班板'])
            action = dict(type='notice', text=rng.choice(['夜班谁接的钥匙？','灌溉的水够吗？','晚上哪处暗？']),
                          gathering=dict(day=state['day'],place=room), postedAt=floor)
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
    parser.add_argument('--map-version', type=int, choices=(1,2,3), default=CONTROL_MAP_VERSION)
    parser.add_argument('--social', action='store_true', help='add optional evening tables and inspect the resulting trace')
    parser.add_argument("--profiles", choices=("classic","varied"), default="classic")
    args=parser.parse_args()
    totals=Counter()
    for seed in range(args.first,args.first+args.count):
        try:
            day,won,n=play(seed,args.variant,args.map_version,args.social,args.profiles)
        except Exception:
            print(f'请复现 --first {seed} --count 1 --variant {args.variant} --map-version {args.map_version} --profiles {args.profiles}' + (' --social' if args.social else ''),flush=True)
            raise
        totals['守住' if won else '失控']+=1
        totals['动作数']+=n
        if (seed-args.first+1)%20==0:
            print(seed,dict(totals),flush=True)
    print(dict(totals),flush=True)
