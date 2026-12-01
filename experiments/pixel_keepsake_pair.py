"""Replay only player commands, branching when the first eligible signed description arrives."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bunker.pixel.campaign import BOARDS, LOAN
from bunker.pixel.server import Session


def dump_events(path, rows):
    with path.open('x', encoding='utf-8') as file:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=file)


def compare(output, seed, civic=False, scope=False):
    output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as temp:
        session = Session(Path(temp)/'slot.json', offline=True)
        act = session.action
        act(dict(type='new', mode='campaign', opening='routine', profiles='varied', seed=seed))
        state = act(dict(type='perspective', value='mayor'))
        while not state['outcome']:
            offers = [e for e in state['inbox'] if e.get('keepsakeAction')=='offer'
                      and (not civic or e['from'] in LOAN)]
            if offers:
                break
            if civic and state['time']=='08:00':
                act(dict(type='order', id='extend'))
            state = act(dict(type='advance', target='step'))
        if state['outcome']:
            raise ValueError(f'种子{seed}本局结束前未收到符合条件的署名记录')
        offer = offers[0]
        subject, witness = offer['keepsake'], offer['from']
        act(dict(type='save'))
        common = session.path.read_bytes()
        (output/'common.json').write_bytes(common)
        print(f'共同起点 第{state["day"]}天{state["time"]}，种子{seed}，{witness}递交{offer["itemName"]}')
        print('存档 SHA-256', hashlib.sha256(common).hexdigest())
        branches = ('accurate', 'overreach') if scope else ('wait', 'file') if civic else ('post', 'file')
        for branch in branches:
            state = act(dict(type='load'))
            assert session.world.dump() == json.loads(common)['world']
            claim_id = ''
            if scope:
                dept = next(p['dept'] for p in state['people'] if p['name']==witness)
                item = offer['itemName']
                claim = (f'{witness}只同意公开{item}的实物特征。' if branch=='accurate'
                         else f'{witness}同意公开{item}的物主姓名和家里传闻。')
                claim_id = act(dict(type='notice', text=claim, postedAt=BOARDS[dept]))['board'][-1]['id']
            elif branch != 'wait':
                act(dict(type='order', id=f'keepsake/{subject}/{branch}'))
            if civic:
                act(dict(type='letter', to=witness, text='我答应你今天补休。'))
            while not state['outcome']:
                g = session.world
                if civic and g.hour==8:
                    act(dict(type='order', id='extend'))
                state = act(dict(type='advance', target='step'))
            world = session.world.data
            dump_events(output/(branch+'.jsonl'), world['log'])
            dump_events(output/(branch+'-mayor.jsonl'), state['events'])
            reports = [e for e in world['log'] if e.get('keepsake')==subject or e['id']==claim_id or
                       (civic and e.get('civicChoice') and e['from']==witness)]
            print(branch, state['outcome']['title'])
            for e in reports:
                if e.get('keepsakeAction') != 'read':
                    print(f" D{e['day']} {e['time']} {e['from']} → {e['to']}　{e['text']}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--seed', type=int, default=4)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--scope', action='store_true', help='对照如实张贴和越过原署名范围后谁实际提出更正。')
    mode.add_argument('--civic', action='store_true', help='续借造成欠休，比较收据和待办如何影响签名。')
    args = parser.parse_args()
    compare(args.output, args.seed, args.civic, args.scope)
