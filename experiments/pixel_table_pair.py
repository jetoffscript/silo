"""Run the same floor poster with and without a callable evening table."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker.pixel.campaign import Campaign
from bunker.pixel.perspective import mayor_view


def compare(seed):
    root = Campaign(seed, opening='routine')
    text = '来听听夜班的人怎么交钥匙。'
    for title in ('普通通告', '可赴约通告'):
        game = Campaign.restore(root.dump())
        cmd = dict(type='notice', text=text, postedAt='下层换班板')
        if title == '可赴约通告':
            cmd['gathering'] = dict(place='中层食堂', day=1)
        game.act(cmd)
        poster = game.data['notices'][-1]
        while (game.day, game.hour) < (1,20):
            game.act(dict(type='advance'))
        logs = game.data['log']
        table = game.data['tables'][0] if game.data['tables'] else {}
        read = {n: next(m['time'] for m in p['memory'] if m['source'] == poster and m['tag'] == 'notice')
                for n,p in game.people.items() if poster in p['heard']}
        mail = [e for e in logs if e['id'] in table.get('shared', {}).values()]
        print(json.dumps(dict(seed=seed, branch=title, poster=poster, read=read,
                              relayed=[dict(id=e['id'], sender=e['from'], recipient=e['to'], time=e['time']) for e in mail],
                              table=[e for e in logs if e.get('tableAction')],
                              mayor=[e for e in mayor_view(game.snapshot())['inbox'] if '抄给你我亲眼见的签到页' in e['text']]),
                         ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('seed', type=int, nargs='?', default=8)
    compare(parser.parse_args().seed)
