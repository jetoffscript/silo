"""Bridge the playable pixel shift to the existing resident simulation."""
import io
import json


from bunker.paths import ROOT
from bunker.simulation.checkpoint import restore_data, snapshot
from bunker.simulation.game import Game
from bunker.simulation.world import ROSTER
from bunker.pixel.space import CONTROL_MAP_VERSION, arrive, layout, route
from bunker.simulation.term import DURATIONS, ONE, THREE
from bunker.simulation.council import PILOT
import re
from bunker.pixel.mail import compose, physical_request
from bunker.agents.memory import recall

BASE = ROOT / 'examples/排班期限/排班前.save.json'


class Shift:
    def __init__(self, seed, responder, saved=None, *, map_version=CONTROL_MAP_VERSION):
        self.log = io.StringIO()
        self.game = Game(responder, self.log)
        restore_data(self.game, saved['game'] if saved else json.loads(BASE.read_text()))
        self.game.decision_seed = seed
        self.events = saved['events'] if saved else []
        self.readers = saved['readers'] if saved else {}
        self.routes = saved.get('routes', {}) if saved else {}
        self.map_version = saved.get('mapVersion', 1) if saved else map_version
        self.positions = {}
        for name, resident in self.game.world.people.items():
            path = self.routes.get(name)
            tile = path[-1] if path else arrive(name, resident.location, self.positions.values(), self.map_version)
            self.positions[name] = tile
        if not saved:
            for mail in self.game.mayor_mail:
                self.record('report' if mail['to'] == '市长' else 'letter', mail['from'], mail['to'], mail['text'], mail['time'])

    def record(self, kind, sender, to, text, stamp=None):
        _, day, _, time = (stamp or self.game.clock()).split()
        row = dict(id=len(self.events)+1, day=int(day), time=time, kind=kind, to=to, text=text)
        row['from'] = sender
        self.events.append(row)
        return row

    def observe_board(self):
        for notice in [e for e in self.events if e['kind']=='notice']:
            read = self.readers.setdefault(str(notice['id']), [])
            for name, person in self.game.world.people.items():
                if person.location == '农场门口' and name not in read:
                    read.append(name)
                    person.observations.append('在农场门口亲眼读到市长通告：'+notice['text'])
                    self.record('action', name, '', '在农场门口读了通告：'+notice['text'])

    def collect(self):
        for line in self.log.getvalue().splitlines():
            e = json.loads(line)
            kind = e['event']
            if kind in ('resident_message','world_report','reply','delivered'):
                self.record('report' if kind=='world_report' else 'letter', e['sender'], e['recipient'], e['text'], e['time'])
            elif kind == 'model_error':
                raise RuntimeError('居民推理失败，请检查终端中的模型配置后重试：' + str(e.get('detail', '未知错误')))
            elif kind in ('term_attendance','term_signature'):
                self.record('action', e['resident'], '', e['action'], e['time'])
        self.log.seek(0)
        self.log.truncate()
        self.observe_board()

    def agreement_answer(self, name, question):
        if not re.search(r'协调[席时会]|原(?:来)?(?:的)?约定|原提案|原协议|联班修订案', question):
            return None
        if not re.search(r'[？?]|原话|多久|期限|几班|几天|转述|亲自|告诉我|请说', question):
            return None
        council, term = self.game.council, self.game.term
        if name in council.pilot_signers:
            role = '这份修订案是我提出并签署的' if name == council.petitioner else '我签署了这份修订案'
            answer = f'{role}。原文是「{PILOT}」'
        elif len(term.sources.get(name, ())) > 1:
            source = term.sources[name][-2]
            answer = f'我听{source}转述，原约定是「{PILOT}」'
        else:
            return '我没有亲自签这份约定，手头也没有同事转来的原话。'
        if term.command and name in term.crew:
            answer += '我后来收到的市长排班单写的是' + ('试行一班。' if term.command == ONE else '连续三班。')
        return answer

    def act(self, cmd):
        g = self.game
        places = {n:p.location for n,p in g.world.people.items()}
        kind = cmd['type']
        if g.term.closed:
            raise ValueError('本班点名已完成，可读档重玩或开启十天任期。')
        if kind=='notice':
            self.record('notice','市长','农场门口',cmd['text'])
        elif kind=='letter':
            # Direct delivery avoids reinterpreting quoted recipients in a private letter.
            name, body = cmd['to'], cmd['text']
            g.deliver_mayor_letter(name, body)
            p = g.world.people[name]
            history = [m['content'] for m in g.history[name][1:-1]]
            context = [f"我在{p.location}，担任{ROSTER[name]['岗位']}。", *recall(p.observations,body), *history[-4:]]
            answer = physical_request(body, p.location) or self.agreement_answer(name, body) or compose(g.respond,name,body,context)
            if answer:
                g.history[name].append({'role':'assistant','content':answer})
                g.record_mail(name,'市长',answer,'reply')
                g.emit('reply',sender=name,recipient='市长',text=answer)
            g.wait()
        elif kind=='order' and cmd['id'] in ('one','three'):
            g.turn(ONE if cmd['id']=='one' else THREE)
        elif kind=='advance':
            if cmd['target']!='step' and not g.term.command:
                raise ValueError('请先签发排班，或单步推进继续观察。')
            count = 1 if cmd['target']=='step' else max(1,g.term.start+4-g.minutes)
            for _ in range(count):
                g.wait()
                self.collect()
        else:
            raise ValueError('当前无法办理这个动作。')
        self.collect()
        stationary = {n:self.positions[n] for n,p in g.world.people.items() if p.location == places[n]}
        destinations = dict(stationary)
        for n,p in g.world.people.items():
            if n not in stationary:
                destinations[n] = arrive(n, p.location, destinations.values(), self.map_version)
        self.routes = {n:route(self.positions[n],tile,self.map_version) for n,tile in destinations.items()}
        self.positions = destinations

    def dump(self):
        return dict(game=snapshot(self.game),events=self.events,readers=self.readers,routes=self.routes,mapVersion=self.map_version)

    def snapshot(self):
        g=self.game
        _,day,_,time=g.clock().split()
        h,m=map(int,time.split(':'))
        people=[]
        for name,p in g.world.people.items():
            r=ROSTER[name]
            anchor = self.positions[name]
            floor = anchor['floor']
            people.append(dict(position=anchor,route=self.routes.get(name,[anchor]),name=name,role=r['岗位'],dept=r['部门'],place=p.location,floor=floor,activity='在联班岗位值班' if name in g.term.arrived else '值守'+p.location))
        next_shift=None
        if g.term.command:
            _,d,_,hm=g.clock(g.term.start+4-g.minutes).split()
            hh,mm=map(int,hm.split(':'))
            next_shift=dict(day=int(d),minute=hh*60+mm, shifts=DURATIONS[g.term.command])
        return dict(map=layout(self.map_version),mode='shift',seed=g.decision_seed,day=int(day),time=time,minute=h*60+m,people=people,events=list(self.events),inbox=[e for e in self.events if e['to']=='市长'],board=[e for e in self.events if e['kind']=='notice'],orders=[] if g.term.command else [dict(id='one',label=ONE),dict(id='three',label=THREE)],shiftComplete=g.term.closed,nextShift=next_shift,outcome=None,backend='本机 Qwen · 居民独立推理',briefing=g.reports[-1][1] if g.term.closed else '三层代表签下原约定：联合值班先试行一班，到点各部门可恢复原班。签发四分钟后点名。')
