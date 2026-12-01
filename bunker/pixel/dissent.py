"""A worker can wait for a personally received promise before renewing a public signature."""
import json
import re

from bunker.agents.inference import action_text, split_priority
from bunker.pixel.society import requested_day


def _personal_offer(game, name):
    notes = {m['source']:m for m in game.people[name]['memory']}
    for vow in reversed(game.data['pledges']):
        source = vow['source']
        if vow['to'] != name or vow['due'] != game.day or source not in notes:
            continue
        note = notes[source]
        if note['basis'] not in ('市长来信','公开原文'):
            continue
        return vow
    return None


def _mayoral_history(game, person):
    for note in reversed(person['memory']):
        if note['tag'] not in ('kept_word', 'broken'):
            continue
        event = game.data['log'][int(note['source'][1:]) - 1]
        if '市长' in (event['from'], event['to']):
            return note
        if event.get('keepsakeAction') == 'read':
            posting = game.data['log'][int(event['because'][1:]) - 1]
            if posting['from'] == '市长':
                return note
    return None


def renew(game, name):
    person = game.people[name]
    if game.data['mapVersion'] < 3 or person['debt'] < 2:
        return True
    offer = _personal_offer(game,name)
    if not offer:
        return True
    history = _mayoral_history(game, person)
    trust = person['trust'].get('市长',50)
    price = person['debt'] * 5 + person['grievance'] * 2
    # A written promise buys less time for somebody who has repeatedly been left on shift.
    comfort = trust - price + (8 if '轮休' in person['priority'] else 0) + (10 if history else 0)
    reason = ''
    vote,wait = '仍在申诉页签名','先等今晚交班'
    if history and history['tag'] == 'broken':
        decision,backend = vote,'本人记录'
        reason = '上次我亲自等过，交班时并没有兑现。'
    else:
        decision = wait if comfort >= 30 + game._roll(name,'给承诺留一班')//4 else vote
        backend = '本地规则'
        if game.decider:
            menu = sorted([vote,wait],key=lambda m:game._roll(name,offer['source']+m))
            payload = dict(本人=name,工作侧重=person['priority'],未还班数=person['debt'],
                           对市长的信任=trust,我收到的原话=offer['text'],上一次的结果=history['text'] if history else '没有',
                           可选行动=menu)
            try:
                messages=[dict(role='system',content='你在换班板前。市长答应这个晚班还休或归岗，现场还未交班。你可以签申诉要求兑现，也可以等今晚。仅选一个行动。'),
                          dict(role='user',content=json.dumps(payload,ensure_ascii=False))]
                raw=game.decider(messages,game._roll(name,'个人续签'+offer['source']))
                parsed=action_text(split_priority(raw)[0]) if isinstance(raw,str) else ''
                if parsed in menu:
                    decision,backend=parsed,game.model_label+'决策'
                else:
                    backend='本地规则（模型未选中有效项）'
            except Exception:
                backend='本地规则（模型未能应答）'
    if not reason and history:
        reason = history['text']
    item = '补休' if offer['kind']=='rest' else '归还原岗'
    note = game._event('decision', name, '',
                       f'我还有{person["debt"]}班轮休没拿。市长写给我的{item}要到今晚才验。{reason}我选了“{decision}”。',
                       because=offer['source'], place=person['place'], civicChoice='wait' if decision==wait else 'sign',
                       prior=history['source'] if history else None, backend=backend)
    game._remember(name,'civic_choice',note['text'],note['id'])
    if decision==wait:
        # The board records the act of withholding a signature. The correspondence stays private.
        game._action(name,'在申诉页边上写下“我等今晚交班再看”，这一轮没有续签。','held_signature')
    return decision==vote


def query(game,name,text):
    if not re.search(r'申诉|签申诉|联名|续签|改班表|反对市长',text) or not re.search(r'为什么|为何|怎么想|怎么选|签没签|你签|肯不肯|签了没',text):
        return None
    if any(other != name and other in text for other in game.people):
        return None
    day=requested_day(text,game.day)
    records=[m for m in game.people[name]['memory'] if m['tag']=='civic_choice' and (day is None or m['day']==day)]
    if not records:
        return None
    row=records[-1]
    return row['text'],row['source']
