"""Replayable model-as-player trials. The mayor sees only public papers and available actions.

The model playing mayor has no imports from the simulation, access to residents' sheets, or
information about the expected ending. The separate game service can run on another port.
"""
import argparse
import json
from pathlib import Path
import random
import re
import sys
import time
from urllib.request import Request, urlopen

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bunker.agents.inference import load_responder, MODEL_ID, MODEL_REVISION

CHAIRS = (
    '你重视身边人的生活，愿意先听居民的请求。',
    '你重视粮食和供水，不想让农场枯萎。',
    '你重视把工作及时办完，也得让人愿意接班。',
    '你重视有依据的承诺，希望十天后大家还肯让市政安排值班。',
)


def available(state):
    options = [('先观察一班', None)]
    for item in state['orders']:
        options.append((item['label'],dict(type='order',id=item['id'])))
    env = state['environment']
    pinned = env.get('workPriority',{})
    for lot in env.get('repairQueue',[]):
        if lot['source'] in pinned.get('eligible',[]) and lot['source'] != pinned.get('chosen'):
            options.append((f"第{pinned['forDay']}天先修{lot['job']}",dict(type='prioritize',source=lot['source'],forDay=pinned['forDay'])))
    return options


def request(url, command=None):
    if command is None:
        call = Request(url+'/api/state')
    else:
        payload = json.dumps(command,ensure_ascii=False).encode()
        call = Request(url+'/api/action',data=payload,headers={'Content-Type':'application/json'})
    with urlopen(call,timeout=100) as response:
        return json.load(response)


def play(url, seed, opening, chair, out, model, profiles="classic"):
    rng = random.Random(seed)
    state = request(url,dict(type='new',mode='campaign',opening=opening,seed=seed,profiles=profiles))
    state = request(url,dict(type='perspective',value='mayor'))
    def emit(**row):
        print(json.dumps(row,ensure_ascii=False,separators=(',',':')),file=out,flush=True)
    emit(type='start',model=MODEL_ID,revision=MODEL_REVISION,seed=seed,opening=opening,profiles=profiles,chair=chair)
    recent = []
    while not state['outcome']:
        day,minute = state['day'],state['minute']
        options = available(state)
        if (minute in (480, 840, 960) or any(e.get("keepsakeAction") == "offer" and
                e["day"] == day and e["time"] == state["time"] for e in state["inbox"])) and len(options)>1:
            rng.shuffle(options)
            papers = [dict(署名=e['from'],时间=e['time'],原话=e['text'])
                      for e in state['inbox'] if e['day']==day][-3:]
            choices = {str(i+1):option for i,option in enumerate(options)}
            menu = {k:v[0] for k,v in choices.items()}
            view = dict(日=day,时=state['time'],桌上=state['briefing'],来信=papers,
                        公告=[e['text'] for e in state['board'] if e['day']==day][-2:],
                        之前签过=recent[-3:],选项=menu)
            prompt = [{'role':'system','content':'你是单人游戏的市长，任期十天。只要泵房和水渠没有同时退回市政班表就能守住地堡。'
                       +chair+'请依据桌上的真实情况，选择一个选项。先写选项数字，再简短说出顾虑。'},
                      {'role':'user','content':json.dumps(view,ensure_ascii=False)}]
            before = time.monotonic()
            raw = model.sample_action(prompt, rng.randrange(2**30))
            first_line = raw.strip().splitlines()[0].replace('**','') if raw.strip() else ''
            choice = re.match(r'^\s*(?:选项|选择|行动|我选(?:择)?|答案)?\s*[：:【\[(#]*\s*(\d{1,2})(?!\d)',first_line)
            selected = choices.get(choice[1]) if choice else None
            if selected and selected[1]:
                state = request(url,selected[1])
                recent.append(f'第{day}天{view["时"]} {selected[0]}')
            emit(type='choice',day=day,minute=minute,public_view=view,raw=raw[:500],
                 recognized=bool(selected),command=selected[1] if selected else None,
                 seconds=round(time.monotonic()-before,2))
        state = request(url,dict(type='advance',target='step'))
    emit(type='ending',day=state['day'],minute=state['minute'],outcome=state['outcome'],
         water=state['environment']['water'],wilted=state['environment']['wilted'],backlog=state['environment']['backlog'])
    return state['outcome']['title']


def main():
    arg=argparse.ArgumentParser()
    arg.add_argument('url')
    arg.add_argument('output',type=Path)
    arg.add_argument('--seed',type=int,default=18)
    arg.add_argument('--count',type=int,default=1)
    arg.add_argument('--paired',action='store_true',help='Four mayoral priorities play exactly the same city opening')
    arg.add_argument('--profiles',choices=('classic','varied'),default='classic')
    args=arg.parse_args()
    model=load_responder()
    with args.output.open('x',encoding='utf-8') as out:
        for offset in range(args.count):
            seed=args.seed+offset
            opening=('routine','oldworks','rupture')[offset%3]
            chairs=CHAIRS if args.paired else [CHAIRS[offset%len(CHAIRS)]]
            for chair in chairs:
                print(seed,opening,play(args.url,seed,opening,chair,out,model,args.profiles),flush=True)


if __name__=='__main__':
    main()
