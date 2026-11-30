"""Run ordinary seeded terms; count observed interactions and broken spatial invariants."""
import argparse
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker.pixel.campaign import Campaign
from bunker.pixel.space import STAIR


def check_routes(state):
    floors = {level['floor']:level['tiles'] for level in state['map']['floors']}
    blocked = {level['floor']: {tuple(point) for point in level.get('obstacles', ())}
               for level in state['map']['floors']}
    for person in state['people']:
        walk = person['route']
        if not walk or walk[-1] != person['position']:
            raise ValueError(f"{person['name']}路线未到实际落脚点")
        for p in walk:
            if (p['x'], p['y']) in blocked[p['floor']]:
                raise ValueError(f"{person['name']}走进了家具 {p}")
        for a,b in zip(walk,walk[1:]):
            distance = sum(abs(a[k]-b[k]) for k in ('floor','x','y'))
            if distance != 1 or floors[b['floor']][b['y']][b['x']] == '#':
                raise ValueError(f"{person['name']}路线中断 {a} → {b}")
            if a['floor']!=b['floor'] and (a['x'],a['y'])!=STAIR:
                raise ValueError(f"{person['name']}未经过楼梯")


def play(seed, policy):
    game = Campaign(seed)
    state = game.snapshot()
    while not state['outcome']:
        if state['time']=='08:00' and policy!='watch':
            for choice in (('one','water') if policy=='honor' else ('extend',)):
                game.act(dict(type='order',id=choice))
        state = game.act(dict(type='advance',target='step'))
        check_routes(state)
    events = state['events']
    meetings = [e for e in events if e.get('duringWalk')]
    pairs = {tuple(sorted((e['from'],e['to']))) for e in meetings}
    voices = {name for pair in pairs for name in pair}
    arrived = [e for e in events if e.get('socialAction')=='arrived']
    repeats = Counter(e['text'] for e in events if e['kind']=='talk')
    print(f"{seed:>4}  {policy:>6}  D{state['day']:02d}  {state['outcome']['title']}  "
          f"路遇交谈{len(meetings)}句／{len(pairs)}对／{len(voices)}人  赴约{len(arrived)}人次  "
          f"完全相同的重复对白{sum(n-1 for n in repeats.values())}句")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('seeds', nargs='*',type=int,default=[18,19,20])
    for seed in parser.parse_args().seeds:
        for policy in ('watch','honor','extend'):
            play(seed,policy)
