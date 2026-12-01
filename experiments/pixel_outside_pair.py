"""Fork at an actual reading of a signed extract; ask one reader or stay silent."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker.pixel.campaign import Campaign
from bunker.pixel.keepsakes import ITEMS


def candidates(seed):
    game = Campaign(seed, opening='seed', profiles='varied', map_version=3)
    tried = set()
    while not game.data['outcome']:
        for action in list(game._orders()):
            if action['id'].startswith('keepsake/') and action['id'].endswith('/post'):
                game.act(dict(type='order', id=action['id']))
        for key, case in game.data['keepsakes'].items():
            if case['state'] != 'post' or game.day >= 10:
                continue
            for name, resident in game.people.items():
                if name in (case['owner'], case['witness']) or case['decision'] not in resident['heard']:
                    continue
                if (name, key) not in tried:
                    tried.add((name, key))
                    yield game.dump(), key, name
        game.act(dict(type='advance', target='step'))


def branch(state, case, subject, ask):
    game = Campaign.restore(state)
    start = len(state['log'])
    if ask:
        game.act(dict(type='letter', to=subject, text=f"关于{ITEMS[case][0]}的记录，这件事让你想亲自去看看外面的世界吗？"))
    stop_day = min(10, game.day + 2)
    while not game.data['outcome'] and (game.day, game.minute) < (stop_day, 15 * 60):
        game.act(dict(type='advance', target='step'))
    return [e for e in game.data['log'][start:] if
            (e.get('keepsake') == case and e.get('keepsakeAction') in ('ask', 'answer', 'introduce', 'inspect', 'decline', 'update', 'miss'))
            or (subject == e['from'] and e.get('outsideStance'))]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--seeds', type=int, default=32)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf-8', buffering=1) as out:
        for seed in range(args.seeds):
            for state, key, name in candidates(seed):
                control, question = (branch(state, key, name, ask) for ask in (False, True))
                print(json.dumps(dict(seed=seed, day=state['day'], hour=state['hour'], case=key, name=name,
                                      control=control, question=question), ensure_ascii=False), file=out)
