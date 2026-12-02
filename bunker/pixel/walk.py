"""Local field news exchanged on the way to work, and optional off-duty verification."""
import re

from bunker.pixel.pursuits import PROFILES, SAMPLES
from bunker.pixel.society import ON_DUTY, public_topics, requested_day, walk_line
from bunker.simulation.world import ROSTER


CANAL = '中层水渠'
SHELF = '下层工具间'
WATER = re.compile(r'水表还剩(\d+)格')
SAMPLE_TAGS = {'pattern_made','pattern_checked','pattern_used','table_trial_used'}
FIELD_TAGS = SAMPLE_TAGS | {'water','dry','shared_tool','worked','repair','bench_signature','walk_checked'}


def original(game, source):
    return game.data['log'][int(source[1:])-1]


def field_fact(game, name, note, row):
    """Only someone's own work, a publicly signed object or a witnessed reading."""
    tag, site = note['tag'], row.get('place')
    if not site or row['kind'] not in ('action','talk'):
        return None
    if tag in ('water','dry') and site == CANAL and name in (row['from'],row['to']):
        meter = WATER.search(row['text'])
        if not meter:
            return None
        reading = int(meter[1])
        return dict(kind='water', key=f"water/{row['day']}/14/{reading}", value=reading,
                    description=f'我在渠边读到水表是{reading}格',site=site)
    if tag == 'shared_tool' and site == SHELF:
        # Both partners have this note only after personally hanging their lamp.
        return dict(kind='lamp',key='lamp/'+row['id'],value=row['id'],site=site,
                    description='我把修亮的手灯挂到了工具间公架，架签上有我们的名字')
    if row['from'] != name:
        return None
    if tag == 'walk_checked' and row.get('newsKind')=='water' and row.get('changed'):
        reading=row['observed']
        return dict(kind='water',key=f"water/{row['day']}/{row['time']}/{reading}",value=reading,site=site,
                    description=f'我自己再到渠边对过表，读到{reading}格')
    if tag in SAMPLE_TAGS:
        cfg=PROFILES[name]
        action={'pattern_made':'做了一份','pattern_used':'改过自己的','pattern_checked':'重新核过',
                'table_trial_used':'重新核过'}[tag]
        return dict(kind='sample',key='sample/'+row['id'],value=cfg['做法'],site=site,
                    description=f"我在{site}{action}记着{cfg['对象']}的{SAMPLES[cfg['做法']]}")
    if tag=='worked':
        return dict(kind='work',key=f"roster/{row['day']}/{site}",value='',site=site,
                    description='我在检修台'+row['text'].removesuffix('。'))
    if tag=='repair' and row.get('trainingAction')=='verified':
        return dict(kind='work',key='work/'+row['id'],value='',site=site,
                    description=f"我在泵房亲手签了{row['trainingJob']}的复测栏")
    if tag=='bench_signature' and row.get('repairs'):
        jobs='、'.join(dict.fromkeys(lot.get('job') or '未分项工件' for lot in row['repairs']))
        return dict(kind='work',key='work/'+row['id'],value='',site=site,description=f'我在{site}签过{jobs}的验收栏')
    return None


def shareable_topic(name, tag, row):
    if tag=='notice':
        return row['kind']=='notice'
    if row['kind']=='action':
        return row['from']==name
    return row['kind']=='talk' and row.get('place')==CANAL and name in (row['from'],row['to'])


def prepare(game, views):
    for n,p in game.people.items():
        state=p.setdefault('walkNews',{})
        fresh={}
        safe_topic=None
        for note in reversed(p['memory']):
            if game.day-note['day']>2:
                continue
            tag=note['tag']
            if tag not in FIELD_TAGS and (safe_topic or tag not in public_topics):
                continue
            row=original(game,note['source'])
            if not safe_topic and tag in public_topics and shareable_topic(n,tag,row):
                safe_topic=note
            if tag not in FIELD_TAGS:
                continue
            fact=field_fact(game,n,note,row)
            if fact and fact['key'] not in fresh:
                fresh[fact['key']]=dict(fact,source=row['id'],day=row['day'],time=row['time'])
        views[n].update(topic=safe_topic,news=list(fresh.values()),known=set(fresh)|set(state.get('heard',{})),
                        told=dict(state.get('told',{})),lastNews=state.get('lastDay',0),
                        checked=state.get('checked',{}).copy(),check=bool(state.get('pending')),
                        working=p['shift'] in ON_DUTY or (n in game.data['site_crew'] and 9<=game.hour<18),
                        contacts=set(p['contacts'])|set(state.get('met',{})))


def relevance(name, listener, sender, fact):
    cfg=PROFILES[name]
    dept=ROSTER[name]['部门']
    familiar=sender in listener['trust'] and listener['trust'][sender]>=50 or sender in listener['contacts']
    kind=fact['kind']
    if kind=='water':
        interest=dept=='农场' or (fact['value']<=2 and (dept=='机械部' or listener['wish']=='meal'))
    elif kind=='lamp':
        interest=listener['wish']=='bench' or dept=='机械部'
    elif kind=='sample':
        interest=cfg['做法']==fact['value'] or cfg['习惯']=='看样' and familiar
    else:
        interest=dept==ROSTER[sender]['部门'] or '核对' in listener['priority']
    return interest, familiar


def crowded(tick, point, occupied):
    return any(abs(tick-at)<=2 and point['floor']==other['floor']
               and abs(point['x']-other['x'])+abs(point['y']-other['y'])<=2 for at,other in occupied)


def previous_question(game, sender, listener, kind):
    words = {'water': ('水位', '水表'), 'lamp': ('手灯',), 'work': ('检修', '工单'),
             'sample': ('样件', '样品')}.get(kind, ())
    for note in reversed(game.people[sender]['memory']):
        if game.day - note['day'] > 2:
            continue
        row = original(game, note['source'])
        if (row['kind'] in ('letter', 'talk') and row['from'] == listener and row['to'] == sender
                and any(word in row['text'] for word in words)
                and any(word in row['text'] for word in ('？', '?', '请', '想知道'))):
            return row['id']
    return None


def exchange(game,pair,views,moment,tick,point,map_data, *, paths=None):
    first,second=pair
    for n in pair:
        v=views[n]
        if v['lastNews']==game.day or v['energy']<40 or v['debt']>1 or v['working']:
            return False
    options=[]
    for sender,listener in ((first,second),(second,first)):
        v,other=views[sender],views[listener]
        for fact in v['news']:
            key=fact['key']
            if game.day-fact['day']>2 or key in v['told'] or key in other['known']:
                continue
            interest,familiar=relevance(listener,other,sender,fact)
            question = previous_question(game, sender, listener, fact['kind']) if paths is not None else None
            if not question and not interest and not (familiar and fact['kind']=='sample'):
                continue
            priority=(fact['kind']=='water' and fact['value']<=2, bool(question), interest and familiar,
                      fact['kind']=='lamp',fact['day'],fact['time'])
            options.append((priority,sender,listener,fact,interest,familiar,question))
    if not options:
        return False
    _,sender,listener,fact,interest,familiar,shared_question=max(options,key=lambda row:row[:3])
    if game._roll(sender+'>'+listener,'路上近况'+fact['kind'])>=14+14*familiar+8*interest:
        return False
    if paths is not None:
        recipient = views[listener]
        # The recipient independently weighs a stranger's news against existing commitments.
        urgency = fact['kind'] == 'water' and fact['value'] <= 2
        willingness = recipient['energy'] // 2 + recipient['trust'].get(sender, 45) // 2
        willingness += 20 * urgency - 16 * recipient['committed']
        if game._roll(listener, '停步听' + sender + fact['key']) >= willingness:
            return False
    when='今天' if fact['day']==game.day else f"第{fact['day']}天"
    statement=f"{when}{fact['time']}，{fact['description']}。"
    def say(a,b,body,tag,**metadata):
        return walk_line(game,a,b,body,tag,moment,tick,point,map_data,paths=paths,newsKind=fact['kind'],**metadata)
    report=say(sender,listener,('上次你问的事，我刚好有记录。' if shared_question else '') + statement,'walk_heard',walkAction='news',because=fact['source'],fieldKey=fact['key'])
    if shared_question:
        report['replyTo'] = shared_question
    a,b=game.people[sender],game.people[listener]
    a['walkNews'].setdefault('told',{})[fact['key']]=report['id']
    b['walkNews'].setdefault('heard',{})[fact['key']]=report['id']
    for person,other in ((a,listener),(b,sender)):
        person['walkNews']['lastDay']=game.day
        person['walkNews'].setdefault('met',{})[other]=game.day
    if fact['kind'] not in ('water','lamp') or not interest:
        return True
    v=views[listener]
    due=game.day+int(game.hour>=20)
    if (due>=game.term_days or v['check'] or v['checked'].get(fact['kind'], -5)>=game.day-2
            or (fact['kind']=='water' and fact['value']>2 and ROSTER[listener]['部门']!='农场')):
        return True
    if not (PROFILES[listener]['习惯']=='自验' or '核对' in v['priority'] or v['trust'].get(sender,48)>=58):
        return True
    if v['committed']:
        say(listener,sender,'我晚上的约已经定了，这趟不改。这个先记作你看到的。','walk_kept_plan',
            walkAction='keep_plan',because=report['id'])
        return True
    if v['energy']<50 or v['debt']:
        return True
    place=fact['site']
    body=f"我想在第{due}天收工后去{place}对一眼，若跟你看到的不一样，再给你捎信。"
    intent=say(listener,sender,body,'walk_intent',walkAction='intend_check',because=report['id'])
    b['walkNews']['pending']=dict(due=due,kind=fact['kind'],site=place,value=fact['value'],
                                  sender=sender,heard=report['id'],source=intent['id'])
    return True


def later_observation(game, name, plan):
    """Only a record this resident personally witnessed can settle their own check."""
    heard = original(game, plan['heard'])
    for note in reversed(game.people[name]['memory']):
        if (note['day'], note['time']) <= (heard['day'], heard['time']):
            continue
        if note['tag'] not in ('water', 'dry', 'walk_checked', 'tool_pickup'):
            continue
        row = original(game, note['source'])
        if plan['kind'] == 'water':
            if note['tag'] == 'walk_checked' and row.get('newsKind') == 'water' and row['from'] == name:
                return row['observed'], row
            fact = field_fact(game, name, note, row)
            if fact and fact['kind'] == 'water':
                return fact['value'], row
        elif note['tag'] == 'tool_pickup' and row['from'] == name and row.get('because') == plan['value']:
            # The person who collected this specific lamp saw it leave the shelf.
            return False, row
    return None


def missed_check(game, name, plan, reason):
    person = game.people[name]
    heard = original(game, plan['heard'])
    evidence = original(game, heard['because'])
    next_day = game.day + 1
    retry = False
    if plan.get('deferred'):
        choice = '已经改过一晚，我把这条记作未核，等新的消息。'
    elif next_day >= game.term_days or next_day - evidence['day'] > 2:
        choice = '等到下次收工，这条旧消息已经不适合再按原约追下去。'
    elif person['energy'] < 40 or person['debt'] > 1:
        choice = '我得先把欠下的工时和休息补回来，这趟不再另约。'
    elif plan['kind'] == 'water' and plan['value'] > 2:
        choice = '听来的读数还在红线以上，我不另占一晚。'
    else:
        reason_to_check = '上次听到的水位已经碰到红线' if plan['kind'] == 'water' else '那盏有署名的灯还值得找一回'
        choice = f'不过{reason_to_check}，我打算第{next_day}天收工再去。'
        retry = True
    text = f"收工时我{reason}，没去{plan['site']}复核。{choice}"
    action, tag = ('deferred_check', 'walk_deferred') if retry else ('did_not_check', 'walk_no_check')
    event = game._event('decision', name, '', text, place=person['place'], walkAction=action,
                        newsKind=plan['kind'], because=plan.get('deferred', plan['source']))
    game._remember(name, tag, text, event['id'])
    if retry:
        person['walkNews']['pending'] = dict(plan, due=next_day, deferred=event['id'])


def finish_checks(game,reserved):
    for name,p in game.people.items():
        state=p.get('walkNews',{})
        plan=state.get('pending')
        if not plan or plan['due']!=game.day:
            continue
        del state['pending']
        cause = plan.get('deferred', plan['source'])
        later = later_observation(game, name, plan)
        if later:
            value, receipt = later
            detail = f'我已经在渠边亲眼读到{value}格' if plan['kind'] == 'water' else '我自己已经从架上取过这盏灯'
            text = f"路上听{plan['sender']}讲过以后，{detail}，不用再为那句话出门一趟。"
            settled = game._event('decision', name, '', text, place=p['place'], walkAction='already_checked',
                                  newsKind=plan['kind'], because=cause, evidence=receipt['id'])
            game._remember(name, 'walk_already_checked', text, settled['id'])
            state.setdefault('checked', {})[plan['kind']] = receipt['day']
            changed = value != plan['value'] if plan['kind'] == 'water' else not value
            if changed:
                game._letter(name, plan['sender'], text, 'walk_correction', newsKind=plan['kind'], because=settled['id'])
            continue
        if name in reserved or p['shift'] in ON_DUTY or p['energy']<37:
            reason='已经答应赴约' if name in reserved else f"在{p['place']}{p['shift']}" if p['shift'] in ON_DUTY else '精力不够'
            missed_check(game, name, plan, reason)
            continue
        game._move(name,plan['site'],'收工后亲自核对路上听到的消息')
        p['energy']-=2
        if plan['kind']=='water':
            observed=game.data['water']
            changed=observed!=plan['value']
            text=f"路上{plan['sender']}提到当时水表{plan['value']}格。现在我亲自在渠边复核，表上是{observed}格。"
        else:
            lamp=next((l for l in game.data['workshop'] if l.get('source')==plan['value'] and l.get('place')==plan['site']),None)
            observed=bool(lamp)
            changed=not observed
            text=(f"我到工具间公架上核过，找到了{lamp['makers']}署名的那盏手灯。" if lamp else
                  '我到工具间公架上核过，这次没有找到路上说的那盏手灯。')
        e=game._action(name,text,'walk_checked')
        e.update(walkAction='checked',newsKind=plan['kind'],because=cause,observed=observed,changed=changed)
        state.setdefault('checked',{})[plan['kind']]=game.day
        if changed:
            game._letter(name,plan['sender'],text,'walk_correction',newsKind=plan['kind'],because=e['id'])


def answer(game,name,text):
    if not re.search(r'路上|路遇|途中|擦肩',text) or not re.search(r'水表|水位|水渠|手灯|公架|小样|样品|验收|近况|消息',text):
        return None
    if not re.search(r'[？?]|谁|哪里|说了什么|怎么知道|亲自|亲眼|核过',text):
        return None
    p=game.people[name]
    kind='water' if re.search(r'水表|水位|水渠',text) else 'lamp' if re.search(r'手灯|公架',text) else None
    day=requested_day(text,game.day)
    named={n for n in game.people if n in text and n!=name}
    for m in reversed(p['memory']):
        if m['tag'] not in ('walk_heard','walk_checked','walk_no_check','walk_deferred','walk_already_checked','walk_intent','walk_kept_plan','walk_correction'):
            continue
        e=original(game,m['source'])
        if day is not None and m['day']!=day or kind and e.get('newsKind')!=kind:
            continue
        if named and not all(n in m['text'] or n in (e['from'],e['to']) for n in named):
            continue
        if m['tag']=='walk_checked':return '我后来亲自去核过。'+m['text'],m['source']
        if m['tag']=='walk_heard':
            if e['from']==name:return '是我在路上讲的。'+e['text'],e['id']
            return f"这是{e['from']}在路上告诉我的。"+e['text'],e['id']
        return m['text'],m['source']
    return '我自己的路遇和复核记录里还没有这条。',None
