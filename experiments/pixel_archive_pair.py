"""Run two policies from one paused morning. Add --model for the configured local MLX model."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker.pixel.campaign import Campaign
from bunker.pixel.perspective import visible_to_mayor
from bunker.pixel.server import Residents


def play(start, policy, decider):
    world = Campaign.restore(start)
    world.decider = decider
    if policy != 'watch':
        world.act(dict(type='order', id='archive/' + policy))
    world.act(dict(type='advance', target='shift'))
    world.act(dict(type='advance', target='shift'))
    events = [dict(id=e['id'], day=e['day'], time=e['time'], sender=e['from'], target=e['to'],
                   act=e['archiveAct'], text=e['text'], mayorSaw=visible_to_mayor(e),
                   because=e.get('because'), method=e.get('choiceMethod'), route=e.get('choiceRoute'))
              for e in world.data['log'] if e.get('archiveAct')]
    return dict(seed=start['seed'], policy=policy, outcome=world.data['outcome']['title'], events=events)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', nargs='+', type=int, default=[52])
    parser.add_argument('--policies', nargs='+', choices=['hold','permit','invite','watch'], default=['hold','invite'])
    parser.add_argument('--model', action='store_true')
    args = parser.parse_args()
    decider = Residents().menu_choice if args.model else None
    for seed in args.seeds:
        start = Campaign(seed, opening='archive', map_version=3, profiles='varied').dump()
        for policy in args.policies:
            print(json.dumps(play(start, policy, decider), ensure_ascii=False), flush=True)
