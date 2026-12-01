"""Measure when the two-key crisis starts and what a full term costs under visible player policies."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker.pixel.campaign import Campaign
from bunker.pixel.space import MAP_VERSION


POLICIES = ('observe', 'honor', 'extend', 'intervene', 'rotate')


def play(seed, opening, policy, version, profiles="classic"):
    g = Campaign(seed, opening=opening, map_version=version, profiles=profiles)
    first = {}
    days = []
    recent = []
    while not g.data['outcome']:
        state = g.snapshot()
        def available():
            return {o['id'] for o in g.snapshot()['orders']}
        def sign(action):
            if action in available():
                g.act(dict(type='order',id=action))
                recent.append(action)
        if g.hour == 8:
            if policy == 'extend':
                sign('extend')
            elif policy == 'honor':
                sign('one')
            elif policy == 'rotate':
                sign('extend' if g.day % 3 == 1 else 'one')
        if policy == 'intervene' and g.hour == 14:
            reading = next((e['meter'] for e in reversed(state['inbox']) if e['day'] == g.day and 'meter' in e), None)
            if reading is not None and reading <= 2:
                sign('water')
        if policy in ('intervene','rotate') and g.hour == 16:
            today = [e for e in state['board'] if e['day'] == g.day]
            if any(e.get('tag') in ('petition','resolution') for e in today):
                if g.data['loan_mode'] == 'extend':
                    sign('one')
                else:
                    sign('water')
        g.act(dict(type='advance'))
        if g.hour == 16:
            for tag in ('local_petition','petition','resolution'):
                if tag not in first and any(e.get('tag')==tag and e['day']==g.day for e in g.data['log']):
                    first[tag]=g.day
        if g.hour == 18:
            d=g.data
            days.append(dict(day=g.day,water=d['water'],backlog=d['backlog'],wilted=d['wilted'],
                             debt=sum(p['debt'] for p in g.people.values()),
                             grievances=sum(p['grievance'] for p in g.people.values()),
                             hands={x['station']:x['owner'] for x in d['handovers'] if x['day']==g.day},
                             orders=recent))
            recent=[]
    return dict(seed=seed,opening=opening,policy=policy,version=version,profiles=profiles,first=first,
                won=g.data['outcome']['won'],days=days)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--seeds',type=int,default=32)
    parser.add_argument('--map-version',type=int,default=MAP_VERSION)
    parser.add_argument('--profiles', choices=('classic','varied'), default='classic')
    args=parser.parse_args()
    with args.output.open('x',encoding='utf-8',buffering=1) as out:
        for opening in ('routine','rupture'):
            for policy in POLICIES:
                result=Counter()
                for seed in range(args.seeds):
                    row=play(seed,opening,policy,args.map_version,args.profiles)
                    print(json.dumps(row,ensure_ascii=False,separators=(',',':')),file=out)
                    result['survived' if row['won'] else 'lost_D'+str(row['days'][-1]['day'])]+=1
                print(opening,policy,dict(result),flush=True)


if __name__=='__main__':
    main()
