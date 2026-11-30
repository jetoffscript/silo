"""Compare ordinary ten-day dispatches with public water readings and actual worker outcomes."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bunker.pixel.campaign import Campaign


CREW = ('苏牧', '许澄')
POLICIES = ('daily', 'gauge', 'local', 'watch', 'resident')


def original_shift(game):
    """Original formal-water rule, for this comparison only. The reference log predates the edit."""
    if game.hour < 18:
        game._move('许澄', '中层水渠', '开旁通，把水送进苗床')
        game._move('苏牧', '中层水渠', '拆开滤网清淤')
        if game.day == 1 or game._recent('许澄', 'dry'):
            game._talk('苏牧', '许澄', '滤网拔出来了。你开旁通，我在这里盯压力。', 'clean')
        else:
            game._action('许澄', '接过清淤班，打开旁通供水。', 'clean')
    else:
        for n in CREW:
            game._move(n, '中层水渠', '接晚班紧急清通滤网')
            game._action(n, '晚班到渠口清淤，接上旁通。', 'clean')
            game.people[n]['shift'] = '清渠'
    game.data['support_used'] = True
    return 3


def play(seed, policy):
    g = Campaign(seed, map_version=2)
    days = []

    def order(key):
        g.act(dict(type='order', id=key))

    def advance(target='step'):
        return g.act(dict(type='advance', target=target))

    while not g.data['outcome']:
        start = g.day
        observed = lambda: [g.people[n]['energy'] for n in CREW]
        row = dict(day=start, stock=g.data['water'], energy_start=observed(), backlog=g.data['backlog'])
        if policy in ('daily', 'gauge') or (policy in ('local', 'resident') and g.data['backlog'] >= 3):
            order('one')
        if policy == 'daily' or (
            policy in ('local', 'resident') and g.data['damage'] and g.data['damage']['active']
        ):
            order('water')
        while g.hour < 14:
            advance()
        row.update(meter14=g.data['water'], energy14=observed())
        if policy in ('gauge', 'local', 'resident') and g.data['support'] != 'water' and g.data['water'] <= 2:
            proposals = [
                p for p in g.snapshot()['proposals'] if p.get('kind') == 'filter' and p['day'] == start
            ]
            if (
                policy in ('local', 'resident')
                and proposals
                and (g.data['water'] > 0 or policy == 'resident')
            ):
                choices = [c for c in proposals[-1]['choices'] if c['decision'] == 'approved']
                if choices:
                    order(choices[0]['id'])
                else:
                    order('water')
            elif policy != 'resident' or g.data['water'] == 0:
                order('water')
        elif policy == 'local' and g.data['support'] != 'water' and any(p['debt'] for p in g.people.values()):
            if 'rest' in {r['id'] for r in g._orders()}:
                order('rest')
        advance('shift')
        proof = next(
            (
                e
                for e in reversed(g.data['log'])
                if e['day'] == start and e.get('socialAction') == 'formal_water'
            ),
            None,
        )
        row.update(
            meter18=g.data['water'],
            dispatched=g.data['support'] == 'water',
            energy18=observed(),
            yield_units=proof.get('added') if proof else None,
            crew=proof.get('crew') if proof else None,
            wilted=g.data['wilted'],
            owed=sum(p['debt'] for p in g.people.values()),
        )
        days.append(row)
        if not g.data['outcome']:
            advance('day')
    log = g.data['log']
    return dict(
        seed=seed,
        policy=policy,
        won=g.data['outcome']['won'],
        final_day=g.day,
        formal=sum(r['dispatched'] for r in days),
        wilted=g.data['wilted'],
        stock=g.data['water'],
        crew_energy=days[-1]['energy18'],
        low_crew_days=sum(min(r['energy18']) < 35 for r in days),
        back_orders=g.data['backlog'],
        rest_debt=days[-1]['owed'],
        local_shifts=sum(e.get('socialAction') == 'filtered' for e in log),
        crew_social_visits=sum(e.get('socialAction') == 'arrived' and e['from'] in CREW for e in log),
        work=[(r['day'], r['yield_units']) for r in days if r['dispatched']],
        days=days if seed in (18, 23) else None,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--version', choices=('baseline', 'labor'), required=True)
    parser.add_argument('--count', type=int, default=24)
    parser.add_argument('--cost', type=int, help='实验用的正式清渠每人精力消耗覆盖值')
    parser.add_argument('--policies', nargs='+', choices=POLICIES, default=POLICIES)
    args = parser.parse_args()
    if args.version == 'baseline' and args.cost is not None:
        parser.error('旧规则没有清渠体力成本。')
    from bunker.pixel import waterwork as pixel_waterwork

    worker = original_shift if args.version == 'baseline' else pixel_waterwork.work
    label = (lambda g: '派支援班清理水渠') if args.version == 'baseline' else pixel_waterwork.order_label
    with patch.object(pixel_waterwork, 'work', worker), patch.object(
        pixel_waterwork, 'order_label', label
    ), patch.object(pixel_waterwork, 'FULL_COST', args.cost or pixel_waterwork.FULL_COST), args.output.open(
        'x', encoding='utf-8', buffering=1
    ) as out:
        out.write(
            json.dumps(
                dict(
                    version=args.version,
                    seeds=[0, args.count - 1],
                    map_version=2,
                    cost_override=args.cost,
                    policies=args.policies,
                ),
                ensure_ascii=False,
            )
            + '\n'
        )
        for policy in args.policies:
            total = Counter()
            for seed in range(args.count):
                row = play(seed, policy)
                out.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')
                for k in (
                    'won',
                    'formal',
                    'wilted',
                    'low_crew_days',
                    'back_orders',
                    'rest_debt',
                    'local_shifts',
                    'crew_social_visits',
                ):
                    total[k] += row[k]
            print(policy, dict(total), flush=True)


if __name__ == '__main__':
    main()
