"""Replay old automatic answers, current answers, and private date corrections across four policies."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bunker.pixel.campaign import Campaign


def term(seed, policy, mode):
    g = Campaign(seed, map_version=3, negotiated_relief=mode != 'historical')
    seen = set()
    while not g.data['outcome']:
        if g.hour == 8:
            if (
                policy == 'extend'
                or policy == 'mixed'
                and g.day in (1, 5, 8)
                or policy == 'water_extend'
                and g.day >= 7
            ):
                g._order('extend')
            elif policy == 'water_extend':
                g._order('water')
        if mode == 'correct':
            for e in g.data['log'].copy():
                if e['id'] in seen or e.get('coverAction') != 'needs_date':
                    continue
                seen.add(e['id'])
                if (g.day, g.hour) >= (e['due'], 16):
                    continue
                g.act(
                    {
                        'type': 'letter',
                        'to': e['contact'],
                        'text': f"第{e['due']}天18时，请替{e['from']}到{e['place']}接一班。",
                    }
                )
            for e in g.data['log'].copy():
                if e['id'] in seen or e['to'] != '市长' or not e.get('because') or not e.get('replyTo'):
                    continue
                basis = g.data['log'][int(e['because'][1:]) - 1]
                if basis.get('coverAction') == 'counter':
                    seen.add(e['id'])
                    g.act({'type': 'letter', 'to': e['from'], 'replyTo': e['id'], 'text': '我同意改期，请向申请人本人确认。'})
        g._step()
    rs = [r for r in g.data['relief'] if r.get('kind') != 'filter']
    outcomes = Counter(r['status'] for r in rs)
    deals = Counter((r.get('bargain') or {}).get('state', '') for r in rs if r.get('bargain'))
    signed = [r for r in rs if r.get('confirmedByMail')]
    for r in signed:
        reply = g.data['log'][int(r['reply'][1:]) - 1]
        assert reply['from'] == r['helper'] and reply['to'] == r['requester']
        if r['status'] == 'done':
            receipts = [
                e
                for e in g.data['log']
                if e.get('socialAction') == 'covered' and e.get('because') == reply['id']
            ]
            assert len(receipts) == 1 and receipts[0]['day'] == r['due']
    return dict(
        seed=seed,
        policy=policy,
        mode=mode,
        day=g.day,
        won=g.data['outcome']['won'],
        outcomes=dict(outcomes),
        pending_date_letters=sum(e.get('coverAction') == 'needs_date' for e in g.data['log']),
        bargained=dict(deals),
        signed_by_mail=len(signed),
        real_handoffs=sum(r['status'] == 'done' for r in signed),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--seeds', type=int, default=24)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf8') as out:
        for policy in ('watch', 'extend', 'mixed', 'water_extend'):
            for seed in range(args.seeds):
                for mode in ('historical', 'current', 'correct'):
                    out.write(json.dumps(term(seed, policy, mode), ensure_ascii=False) + '\n')


if __name__ == '__main__':
    main()
