"""Run the aged workshop twice from one saved morning and retain the signed evidence."""
import argparse
import json
from pathlib import Path
import sys
from collections import Counter
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bunker.pixel.campaign import Campaign


def play(saved, machine, loan=False, continue_repairs=False):
    game = Campaign.restore(saved)
    history = []
    def record_source(event):
        return {k: event[k] for k in ('id','day','time','from','to','text','because','repairs','priorityOrder','repairSigner','wearFault','load','limit') if k in event}
    while not game.data['outcome']:
        if game.hour == 8 and (game.day == 1 or continue_repairs):
            if loan and game.day == 1:
                game.act(dict(type='order', id='one'))
            ref = game.data['machineWear'][machine]['source']
            if ref and len(game.data['repairQueue']) > 1:
                game.act(dict(type='prioritize',source=ref))
        game._step()
        if game.hour == 18:
            day = game.day
            trace = [record_source(e) for e in game.data['log'] if e['day'] == day and (
                'workPriority' in e or 'wearFault' in e or 'meter' in e
                or e.get('repairSigner') or e.get('facilityRecord',{}).get('kind') == 'harvest'
            )]
            history.append(dict(day=day, water=game.data['water'], queue=game.data['repairQueue'].copy(),
                                wilted=game.data['wilted'], evidence=trace))
            # Separate copies freeze the physical counts at this day's closing.
            history[-1]['queue'] = [dict(r) for r in history[-1]['queue']]
    return dict(seed=saved['seed'],priority=machine,loan=loan,continuous=continue_repairs,
                outcome=game.data['outcome'],days=history)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--first',type=int,default=18)
    parser.add_argument('--count',type=int,default=1)
    opt = parser.parse_args()
    counts = Counter()
    with opt.output.open('x',encoding='utf-8') as out:
        for seed in range(opt.first,opt.first+opt.count):
            save = Campaign(seed, opening='oldworks', map_version=3).dump()
            for loan in (False,True):
                for again in (False,True):
                    for key in ('gate','lathe'):
                        row = play(save,key,loan,again)
                        counts[(key,loan,again,row['outcome']['won'])] += 1
                        print(json.dumps(row,ensure_ascii=False,separators=(',',':')),file=out)
    for k,n in counts.items(): print(*k,n)


if __name__ == '__main__':
    main()
