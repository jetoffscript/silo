"""Measure sensitivity of a fully valid local ballot to evidence, including order and wording controls."""
import argparse
import json
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bunker.agents.inference import load_responder
from bunker.pixel.choice import distribution, model_logits, options_in
from bunker.simulation.world import ROSTER
from bunker.pixel.campaign import Campaign

PROBES = (
    ('托寄','送这封信的可用时间', ('我现在有空，路过收件人的门口。','我在值班，交钥匙以后才有空。'),
     ('现在绕过去投','下班以后投','退回原信')),
    ('接班','今晚已知的兼职', ('我已经确认没有其他约定。','我早已答应这个时间在另一层值班。'),
     ('现在回签全班','提议改到明天','婉拒这个班')),
    ('证词','本人的可核实记录', ('我自己在场，看到了签字，有抄下的原值。','我没有收到读数，也没看见有人签单。'),
     ('引述我手里的实测','说明我没有看过原件','先听别人说')),
    ('申诉','市长前次有据的交班', ('上次交班兑现了给我的补休。','上次我仍然被留在工作台，等到交班也没等到替岗。'),
     ('暂时不签，等今晚交班','把名字签在申诉页上')),
)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    opt=parser.parse_args()
    local=load_responder()
    people=Campaign(18,map_version=3).people
    with opt.output.open('x',encoding='utf-8',buffering=1) as out:
        for name,cfg in ROSTER.items():
            for category,field,values,menu in PROBES:
                for i,value in enumerate(values):
                    payload=dict(本人=name,岗位=cfg['岗位'],个人侧重=people[name]['priority'],可选行动=list(menu))
                    payload[field]=value
                    msgs=[dict(role='system',content='你在地堡值班。照自己的这条记录选接下来要做的事情。仅从可选行动中作答。'),dict(role='user',content=json.dumps(payload,ensure_ascii=False))]
                    ts=time.monotonic()
                    probs=distribution(msgs,options_in(msgs),lambda p,l:model_logits(local,p,l))
                    print(json.dumps(dict(who=name,topic=category,condition=i,fact=value,options=list(menu),p=probs,
                                          seconds=round(time.monotonic()-ts,4)),ensure_ascii=False),file=out)
if __name__=='__main__':main()
