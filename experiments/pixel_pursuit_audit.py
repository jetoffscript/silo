"""Read 24 private notebooks, then follow sample work and its evidence through ordinary ten-day terms."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bunker.pixel.campaign import Campaign
from bunker.pixel.notebook import resident_notebook


def follow(g, day, hour):
    while (g.day, g.hour) < (day, hour) and not g.data['outcome']:
        g.act({'type': 'advance', 'target': 'step'})


def audit(g):
    log = {e['id']: e for e in g.data['log']}
    events = [e for e in log.values() if e.get('socialAction', '').endswith('pattern')]
    counters = Counter(e['socialAction'] for e in events)
    for e in events:
        owner = e['from']
        if e.get('breakSource'):
            conflict = log[e['breakSource']]
            assert conflict['day'] == e['day'] - 1 and owner in (conflict['from'], conflict['to'])
        if e['socialAction'] == 'showed_pattern':
            work = log[e['because']]
            assert work['from'] == owner and work['socialAction'] == 'made_pattern'
            assert (work['day'], work['time']) < (e['day'], e['time'])
            participants = {p for p in g.people if any(m['source'] == e['id'] for m in g.people[p]['memory'])}
            assert participants == {e['from'], e['to']}
        if e['socialAction'] == 'used_pattern':
            demo = log[e['because']]
            assert demo['to'] == owner and demo['day'] < e['day'] and demo['technique'] in e['text']
    return dict(
        actions=dict(counters),
        makers=len({e['from'] for e in events if e['socialAction'] == 'made_pattern'}),
        methods_used=len({e['from'] for e in events if e['socialAction'] == 'used_pattern'}),
        morning_work=sum(e['time'] == '08:00' for e in events),
        won=g.data['outcome']['won'],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--seeds', type=int, default=24)
    parser.add_argument('--map', type=int, default=2)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf-8') as out:

        def write(kind, **row):
            out.write(json.dumps(dict(type=kind, **row), ensure_ascii=False) + '\n')

        initial = Campaign(18, map_version=args.map)
        opening = {n: resident_notebook(initial, n) for n in initial.people}
        write(
            'opening',
            seed=18,
            map=initial.data['mapVersion'],
            notebooks=[
                dict(name=n, priority=b['priority'], original_entries=len(b['entries']))
                for n, b in opening.items()
            ],
        )
        for policy in ('watch', 'honor', 'extend'):
            for seed in range(args.seeds):
                g = Campaign(seed, map_version=args.map)
                while not g.data['outcome']:
                    if policy != 'watch':
                        g.act(dict(type='order', id='extend' if policy == 'extend' else 'one'))
                    g.act(dict(type='advance', target='day'))
                write('term', seed=seed, policy=policy, **audit(g))
                if seed == 18 and policy == 'watch':
                    for name in g.people:
                        book = resident_notebook(g, name)
                        known = {
                            m['source']
                            for m in g.people[name]['memory']
                            if m['tag'].startswith(('pattern_', 'sent:pattern_'))
                        }
                        write(
                            'notebook',
                            name=name,
                            priority=book['priority'],
                            entries=[m for m in book['entries'] if m['source'] in known],
                        )
        g = Campaign(4, map_version=args.map)
        g.act(dict(type='advance', target='day'))
        saved = g.dump()
        for loan in (False, True):
            b = Campaign.restore(saved)
            if loan:
                b.act(dict(type='order', id='one'))
            follow(b, 3, 12)
            selected = {
                m['source']
                for m in b.people['顾言']['memory']
                if m['tag'].startswith('pattern_') or m['tag'] == 'worked'
            }
            selected.update(
                m['source']
                for m in b.people['档案值班员']['memory']
                if m['tag'] == 'pattern_feedback' and '顾言' in m['text']
            )
            write(
                'checkpoint_branch',
                seed=4,
                check_day=2,
                check_time='08:00',
                loan=loan,
                events=[e for e in b.data['log'] if e['id'] in selected],
            )
    print(args.output)


if __name__ == '__main__':
    main()
