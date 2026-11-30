"""Compare civic policies with and without resident invitations on the same ten-day seeds."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bunker.pixel.campaign import Campaign
from bunker.pixel.gathering import evidence
from bunker.pixel.pursuits import PROFILES
from bunker.simulation.world import ROSTER


def audit(seed, policy, enabled, map_version):
    game = Campaign(seed, map_version=map_version, resident_tables=enabled)
    started = perf_counter()
    while not game.data['outcome']:
        if game.hour == 8 and policy != 'watch':
            game._order('one' if policy == 'one_water' else 'extend')
            if policy == 'one_water':
                game._order('water')
        game._step()
    elapsed = perf_counter() - started
    log = {e['id']: e for e in game.data['log']}
    actions = Counter(e['tableAction'] for e in log.values() if e.get('tableAction'))
    rows = []
    for table in game.data['tables']:
        host, source = table['host'], table['source']
        poster = log[source]
        assert poster['from'] == host and poster['to'] == table['board'] and 'because' not in poster
        assert PROFILES[host]['对象'] in poster['text']
        paper = next(
            e
            for e in log.values()
            if e.get('tableAction') == 'organize' and e['from'] == host and e['day'] == table['day']
        )
        review = log[paper['because']]
        letter = log[review['because']]
        assert review['from'] == host and letter['to'] == host and letter['text'] not in poster['text']
        sheet = next(
            (e for e in log.values() if e.get('tableAction') == 'sheet' and e['because'] == source), {}
        )
        present = sheet.get('signers', [])
        for n in present:
            assert evidence(game, game.people[n], table)
        demo = next(
            (e for e in log.values() if e.get('tableAction') == 'account' and e['sheet'] == sheet.get('id')),
            {},
        )
        if demo:
            assert set(demo['audience']) == set(present) and demo['from'] == host and host in present
        take = next(
            (
                e
                for e in log.values()
                if e.get('tableAction') == 'take_sample' and e['because'] == demo.get('id')
            ),
            {},
        )
        use = next(
            (
                e
                for e in log.values()
                if e.get('tableAction') == 'use_sample' and e['because'] == take.get('id')
            ),
            {},
        )
        if use:
            assert (
                use['day'] > take['day']
                and use['from'] == take['from']
                and use['place'] == ROSTER[use['from']]['地点']
            )
            assert demo['technique'] in use['text'] and take['from'] in present
            report = next(e for e in log.values() if e.get('because') == use['id'] and e['kind'] == 'letter')
            assert (report['from'], report['to']) == (use['from'], host)
        rows.append(
            dict(
                day=table['day'],
                poster=source,
                board=table['board'],
                room=table['place'],
                host=host,
                motive=paper['id'],
                signers=present,
                demonstrated=bool(demo),
                learner=take.get('from'),
                try_day=use.get('day'),
                use=use.get('id'),
                relay_letters=len(table['shared']),
            )
        )
    return dict(
        seed=seed,
        policy=policy,
        enabled=enabled,
        map=map_version,
        won=game.data['outcome']['won'],
        ended=game.day,
        wilted=game.data['wilted'],
        repairs_pending=game.data['backlog'],
        events=len(log),
        engine_ms=round(elapsed * 1000, 2),
        actions=dict(actions),
        tables=rows,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--seeds', type=int, default=24)
    p.add_argument('--map', type=int, default=3)
    args = p.parse_args()
    with args.output.open('x', encoding='utf-8') as out:
        for policy in ('watch', 'one_water', 'extend'):
            for seed in range(args.seeds):
                for enabled in (bool(seed % 2), not bool(seed % 2)):
                    row = audit(seed, policy, enabled, args.map)
                    out.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(args.output)


if __name__ == '__main__':
    main()
