"""Custody of one original. Only a physical handover changes its holder."""
import json
import re

from bunker.pixel.archive_mail import answer_to_permission, direct_request, latest_loan_record, policy_in, testimony
from bunker.pixel.choice import selected_option
from bunker.pixel import keepsakes
from bunker.pixel.space import arrive, position, route
from bunker.pixel.society import ON_DUTY
from bunker.simulation.world import ROSTER

ARCHIVE = '上层档案室'
TABLE = '中层食堂'
MAYOR = '市长'
POLICIES = {
    'hold': '交班前，原件留在上层档案室。要带出去，请先问我。',
    'permit': '允许把原件带去食堂辨认，请在交班前送回档案室。',
    'invite': '请认得照片的人到上层档案室看原件。',
}


def mail(game, sender, recipient, text, act, cause=None):
    fields = dict(archiveAct=act)
    if cause:
        fields['because'] = cause
    return game._letter(sender, recipient, text, **fields)


def open_case(game):
    keeper = '档案值班员'
    names = sorted(game.people, key=lambda n: (game._roll(n, '合影的旧住户'), n))
    owner = next(n for n in names if ROSTER[n]['部门'] == '农场')
    reader = next(n for n in names if ROSTER[n]['部门'] == '机械部')
    case = dict(keeper=keeper, owner=owner, reader=reader, holder=None, opened=game.day,
                policy='undecided', stage='filed', witnesses={}, returnRequests={})
    game.data['archiveLoan'] = case
    event = mail(game, owner, keeper, f'我把家里的合影寄存在你柜里。{reader}以前和我家住同一层，可能认得照片里的人。今晚他要换班，只能午后去中层食堂碰一面。', 'deposit')
    case['source'] = event['id']
    appointment = mail(game, owner, reader, '我家合影在档案室。午后一点到三点，你能在中层食堂等一等带照片的人吗？', 'appointment', event['id'])
    case['appointment'] = appointment['id']
    opening = mail(game, keeper, MAYOR, f'{owner}把一张合影存在上层档案室。{reader}今天午后在中层食堂，也许认得照片里的人。原件该留在柜里，还是带去见他？交班时我报给你。', 'opening', event['id'])
    opening['mentionedResidents'] = [owner, reader]


def choices(game):
    c = game.data.get('archiveLoan')
    if not c or c['stage'] in ('closed', 'settled') or game.data['outcome']:
        return []
    if game.day == c['opened'] and game.hour < 16:
        labels = dict(hold='原件留柜，外借先问我', permit='准许带去食堂，交班前归还', invite='请辨认人上楼看')
        return [dict(id='archive/' + k, label=v) for k, v in labels.items() if k != c.get('signed')]
    return []


def instruction(game, key):
    c = game.data['archiveLoan']
    e = mail(game, MAYOR, c['keeper'], POLICIES[key], 'instruction')
    apply_instruction(game, c, key, e['id'])


def apply_instruction(game, c, policy, source):
    changed = c['policy'] != policy
    document = game.data['log'][int(source[1:]) - 1]
    if document['from'] == MAYOR and document['kind'] == 'letter':
        document['archiveAct'] = 'instruction'
        c['signed'] = policy
    c.update(policy=policy, instruction=source)
    if changed and c['stage'] in ('send','collect') and policy in ('hold','invite'):
        p = game.people[c['keeper']]
        respects_update = p['trust'].get(MAYOR, 50) + game._roll(c['keeper'], '改口后的取舍') / 4 >= p['concern'] + 12
        alternatives = {True:'写信撤回先前的取件委托', False:'仍按已经托付的安排交接'}
        if choose(game, c['keeper'], '重新核对合影委托', alternatives, respects_update):
            e = mail(game, c['keeper'], c['peer'], '刚收到新的保管交代，我先把原件留在柜里。你不用来取了。', 'cancel_errand', source)
            cancel_pickup(game, c, e['id'])
            c.update(stage='wait', last=e['id'])
    if c['stage'] == 'ask' and policy == 'permit':
        message = f'市长已准许外借，请来取合影，带去中层食堂给{c["reader"]}辨认。'
        e = mail(game, c['keeper'], c['peer'], message, 'errand', source)
        c.update(stage='send', request=e['id'])
    elif c['stage'] == 'ask' and policy == 'hold' and document['from'] == MAYOR:
        c.update(stage='reconsider', refusedException=source)
    elif c['stage'] == 'wait' and changed and policy == 'permit':
        c['stage'] = 'reconsider'
    elif c['stage'] in ('ask','wait','declined') and policy == 'invite':
        e = mail(game, c['keeper'], c['reader'], '原件在上层档案室。你还来得及上楼看看吗？', 'invite', source)
        c.update(stage='invite', request=e['id'])


def cancel_pickup(game, c, source):
    courier = c['peer']
    trip = game.people[courier].get('breakTrip', {})
    if 'archiveSource' in trip and trip['archiveSource'] in (c.get('last'), c.get('request')):
        del game.people[courier]['breakTrip']
        reach(game, courier, ROSTER[courier]['地点'], '撤单后回原岗', source)


def learn_policy(game, c, name, mode, source, channel):
    c.setdefault('localPolicies', {})[name] = dict(mode=mode, source=source, channel=channel)
    if (c['stage'] == 'checking' and name == c.get('peer') and channel == '私信'
            and c['check']['to'] == MAYOR):
        c['stage'] = 'send'
    if mode != 'hold' or c.get('peer') != name:
        return
    if c['stage'] == 'collect':
        trust = game.people[name]['trust']
        step_back = trust.get(MAYOR,50) >= trust.get(c['keeper'],50)
        withdraw = choose(game, name, '重新考虑合影取件', {True:'撤回已经答应的取件',False:'继续原先的约定'}, step_back)
        if withdraw:
            e = mail(game, name, c['keeper'], f'我刚读到{channel}，原件要留柜。先不来取了。', 'retract', source)
            cancel_pickup(game, c, e['id'])
            c.update(stage='declined', last=e['id'])
    elif c['holder'] == name:
        # Receiving a directive after leaving cannot erase the original handover.
        c['returnRequests'][name] = source


def read_notice(game, name, notice):
    c = game.data.get('archiveLoan')
    if not c or not re.search(r'合影|照片|原件', notice['text']):
        return
    notice['archiveAct'] = 'clarification'
    read = game._event('action', name, name, f'在{game.people[name]["place"]}亲自读到市长通告：“{notice["text"]}”',
                       private=True, archiveAct='read', because=notice['id'])
    c.setdefault('noticesRead', {})[name] = notice['id']
    if re.search(r'(从未|一直没(?:有)?|始终没(?:有)?).{0,5}(离开档案室|出过档案室|带出档案室|出柜)', direct_request(notice['text'])):
        sightings = [e for e in game.data['log'] if e.get('archiveAct') == 'view' and
                     e.get('place') == TABLE and name in (e['from'], e['to']) and
                     int(e['id'][1:]) < int(notice['id'][1:])]
        if sightings and notice['id'] not in c.setdefault('challenged', {}).get(name, []):
            c['challenged'].setdefault(name, []).append(notice['id'])
            trust = game.people[name]['trust']
            choices = {MAYOR:'直接私信请市长更正', c['owner']:'先私下问物主', None:'暂时留在心里'}
            if name == c['owner']:
                choices.pop(name)
            confidant = max(choices, key=lambda n: trust.get(n, 50) + game._roll(name, '读完澄清找' + str(n)) // 5)
            target = choose(game, name, '回应合影澄清', choices, confidant)
            if target:
                text = '我刚看了换班板。说原件没离开过档案室，这跟我亲眼在食堂见到的对不上。'
                e = mail(game, name, target, text, 'correction', sightings[-1]['id'])
                e['noticeSource'] = notice['id']
    policy = policy_in(notice['text'])
    if policy:
        learn_policy(game, c, name, policy, notice['id'], '通告')
    if policy and name == c['keeper'] and game.day == c['opened'] and game.hour < 16:
        apply_instruction(game, c, policy, read['id'])
    return True


def read_relays(game, case, arrivals):
    for letter in arrivals:
        if not letter.get('delegation') or not re.search(r'合影|照片|原件', letter['text']):
            continue
        delivery = next((d for d in game.data['delegations'] if d.get('delivery') == letter['id']), None)
        if not delivery:
            continue
        letter['archiveAct'] = 'relay'
        policy = policy_in(delivery['words'])
        if policy:
            recipient = letter['to']
            learn_policy(game, case, recipient, policy, letter['id'], letter['from'] + '转来的口信')
            if recipient == case['keeper'] and game.day == case['opened'] and game.hour < 16:
                apply_instruction(game, case, policy, letter['id'])


def available(game, n):
    p = game.people[n]
    return p['shift'] not in ON_DUTY and p['energy'] >= 30 and n not in game.data['site_crew']


def choose(game, name, task, options, fallback, *, context=None):
    p = game.people[name]
    letters = [dict(谁写的=e['from'], 原话=e['text']) for e in game.data['log']
               if e.get('archiveAct') and e['to'] == name and e['kind'] == 'letter']
    seen = game.data['archiveLoan'].get('noticesRead', {}).get(name)
    if seen:
        e = game.data['log'][int(seen[1:])-1]
        letters.append(dict(谁写的=e['from'], 原话=e['text']))
    facts = dict(本人=name, 正在处理=task, 我的岗位=ROSTER[name]['岗位'], 我在哪里=p['place'],
                 我看重=p['priority'], 我有多少精力=p['energy'], 今天欠休=p['debt'],
                 我收到的消息=letters[-6:], 可选行动=list(options.values()))
    if context:
        facts.update(context)
    winner, method = fallback, '本地规则'
    audit = {'choiceRoute':'个人取舍已定' if len(options) == 1 else '离线规则'}
    if game.decider and len(options) > 1:
        messages = [
            dict(role='system', content='按你本人的经历选一项可行行动。你可以照办、商量或拒绝。只返回所选行动的原文。'),
            dict(role='user', content=json.dumps(facts, ensure_ascii=False)),
        ]
        try:
            raw = game.decider(messages, game._roll(name, task))
            selected = selected_option(raw, facts['可选行动'])
            if not selected:
                audit.update(choiceRoute='模型选择无效', modelAnswer=raw[:300] if isinstance(raw, str) else '')
        except Exception:
            selected = None
            audit['choiceRoute'] = '模型未能应答'
        if selected:
            winner = next(k for k, v in options.items() if v == selected)
            method = game.model_label
            audit['choiceRoute'] = '模型选定'
    game._event('decision', name, name, options[winner], archiveAct='choice', private=True,
                choiceMethod=method, inputs=facts, **audit)
    return winner


def decide(game, c):
    keeper, owner, reader = (c[k] for k in ('keeper','owner','reader'))
    p = game.people[keeper]
    trust = p['trust']
    # A familiar messenger costs less effort. Every candidate still decides for themselves.
    peers = [n for n in game.people if n not in (keeper, reader) and
             (n == owner or n in p['contacts'] or n in trust)]
    peer = max(peers, key=lambda n: trust.get(n, 48) + (8 if n == owner else 0)
               + game._roll(n, '顺路送合影') // 5)
    preference = c['policy']
    scores = {
        'wait': 24 + (100 - p['energy']) / 3 + (18 if not available(game, keeper) else 0),
        'ask': trust.get(MAYOR, 50) / 2 + (23 if preference == 'hold' else 1),
        'invite': 35 + (32 if preference == 'invite' else 0) + (10 if preference == 'hold' else 0),
        'send': p['concern'] * 0.85 + trust.get(owner, 50) * 0.52 + (24 if preference == 'permit' else 0)
                - (trust.get(MAYOR, 50) / 4 if preference in ('hold','invite') else 0),
    }
    weights = {a: value + game._roll(keeper, '照片安排/' + a) / 3 for a, value in scores.items()}
    if c.get('refusedException'):
        del weights['ask']
    action = max(weights, key=weights.get)
    options = dict(wait='先留柜，等物主再来', ask='写信请市长批准外借', invite=f'请{reader}上楼看',
                   send=f'托人带原件：请{peer}带去食堂')
    # Let the language model arbitrate plans this resident would actually consider.
    # A larger local preference gap (e.g. a promise to the owner) settles the issue.
    plausible = {a: options[a] for a in weights if weights[action] - weights[a] <= 18}
    action = choose(game, keeper, '安排合影原件', plausible, action)
    c.update(stage=action, peer=peer)
    if action == 'ask':
        mail(game, keeper, MAYOR, f'{reader}只能趁换班辨认，我想托{peer}带去一趟。能破例外借吗？原件还在柜里。', 'request', c.get('instruction', c['source']))
    elif action == 'invite':
        e = mail(game, keeper, reader, '能上楼到档案室看一张家里留下的合影吗？原件可以在这里翻看。', 'invite', c['source'])
        c['request'] = e['id']
    elif action == 'send':
        when = '交班前' if preference == 'permit' else '随后'
        e = mail(game, keeper, peer, f'你能来档案室取合影，带去中层食堂给{reader}辨认，{when}送回来吗？', 'errand', c['source'])
        c['request'] = e['id']
    else:
        game._event('decision', keeper, keeper, '我今天先收好原件，等物主再来。', private=True, archiveAct='wait')


def witness(game, c, kind, sender, target, text, because):
    event = game._event('action', sender, target, text, place=game.people[sender]['place'],
                        private=True, archiveAct=kind, because=because)
    if sender != target:
        keepsakes.record_positions(game, event)
    for n in {sender, target}:
        game._remember(n, 'archive_seen', text, event['id'])
        c['witnesses'][n] = event['id']
    return event['id']


def answer_request(game, c):
    invite = c['stage'] == 'invite'
    recipient = c['reader'] if invite else c['peer']
    p = game.people[recipient]
    willing = (p['energy'] + p['trust'].get(c['keeper'], 50)
               + game._roll(recipient, '答应照片差事') / 3 >= 126)
    known = c.get('localPolicies', {}).get(recipient)
    conflict = bool(known and known['mode'] == 'hold' and not invite)
    accepts = available(game, recipient) and willing and (
        not conflict or p['trust'].get(c['keeper'],50) > p['trust'].get(MAYOR,50) + 10)
    if available(game, recipient):
        options = {True:'答应上楼辨认' if invite else '答应去取原件并送回', False:'婉拒这趟差事'}
        context = {}
        if conflict:
            mayor_trust = p['trust'].get(MAYOR, 50)
            keeper_trust = p['trust'].get(c['keeper'], 50)
            counter = game.data['log'][int(known['source'][1:])-1]
            context = dict(我读到的保管交代=counter['text'],
                           给我取件委托的人=c['keeper'], 我对委托人的信任=keeper_trust, 我对市长的信任=mayor_trust)
            check = c.get('check', {})
            if check.get('errand') == c['request'] and check.get('answer'):
                evidence = game.data['log'][int(check['answer'][1:])-1]
                if counter.get('archiveAct') == 'relay' and evidence.get('quotedPolicy') == 'permit':
                    accepts = willing and keeper_trust > p['trust'].get(counter['from'], 50)
            elif check.get('errand') != c['request']:
                options.update({c['keeper']:'先向保管人核对外借许可', MAYOR:'先给市长写信核对，我能不能接这趟'})
                if willing and abs(mayor_trust - keeper_trust) <= 8:
                    accepts = MAYOR if mayor_trust > keeper_trust else c['keeper']
        accepts = choose(game, recipient, '回复合影来信', options, accepts, context=context)
        if isinstance(accepts, str):
            subject = '你请我去取合影' if accepts == c['keeper'] else f'{c["keeper"]}请我去取合影'
            text = f'{subject}，但我读到的{known["channel"]}交代原件留柜。我可以接这趟外借吗？'
            question = mail(game, recipient, accepts, text, 'verify', c['request'])
            question['otherSource'] = known['source']
            c.update(stage='checking', check=dict(to=accepts, asked=question['id'], errand=c['request']))
            return
    text = ('我能上楼一趟。' if invite else '我去档案室取，收到再给你写。') if accepts else '我这班腾不出手，不能答应你。'
    if conflict and not accepts:
        text = f'我读到的{known["channel"]}交代过原件留柜。我不带出去，还是请人上楼吧。'
    e = mail(game, recipient, c['keeper'], text, 'accepted' if accepts else 'declined', c['request'])
    c.update(stage=('visit' if invite else 'collect') if accepts else 'declined', last=e['id'])
    if accepts and invite and c.get('attending'):
        c['attending'] = False
        mail(game, recipient, c['owner'], '档案室直接邀我上楼看原件，下午不用在食堂等我。', 'changed_venue', e['id'])


def answer_check(game, case):
    check = case['check']
    keeper = case['keeper']
    if check['to'] != keeper or check.get('processed') or not available(game, keeper):
        return
    check['processed'] = True
    worker = game.people[keeper]
    willing = worker['energy'] + worker['trust'].get(case['peer'], 50) >= 88
    if not choose(game, keeper, '回复取件人对两封信的核对',
                  {True:'回信说明我实际收到的交代', False:'暂时不回这封核对信'}, willing):
        return
    source = case.get('instruction')
    if source:
        document = game.data['log'][int(source[1:])-1]
        text = f'第{document["day"]}天{document["time"]}，我读到的交代是：“{document["text"]}”'
    else:
        text = '我请你去是想赶上物主约好的时间。市长还没给我外借的签字。'
    proof = mail(game, keeper, case['peer'], text, 'verification', source or case['source'])
    proof['replyTo'] = check['asked']
    if source:
        proof['quotedPolicy'] = case['policy']
    check['answer'] = proof['id']
    case['stage'] = 'send'


def reach(game, name, site, activity, source):
    """An accepted errand occupies the same walking clock as a personal break."""
    p = game.people[name]
    if not available(game, name) or p.get('breakTrip'):
        return False
    if p['place'] == site:
        return True
    others = [q['route'][-1] for n, q in game.people.items() if n != name]
    dest = arrive(name, site, others, game.data['mapVersion'])
    steps = route(p['route'][-1], dest, game.data['mapVersion'])[1:]
    if not steps:
        return False
    p.update(breakDay=game.day, breakTrip=dict(site=site, steps=steps, purpose=activity,
                                               wait=0, archiveSource=source))
    game._event('action', name, name, f'从{p["place"]}动身去{site}。', private=True,
                archiveAct='depart', because=source, destination=site)
    return False


def meet(game, first, second, site, activity, source):
    a = reach(game, first, site, activity, source)
    b = reach(game, second, site, activity, source)
    if not (a and b):
        return False
    walk = keepsakes.approach(game, first, second)
    if not walk:
        return False
    keepsakes.walk_up(game, walk)
    return True


def keep_appointment(game, c):
    reader = c['reader']
    if 'attending' not in c and game.minute >= 11 * 60:
        p = game.people[reader]
        attends = (available(game, reader) and p['energy'] + p['trust'].get(c['owner'], 48)
                   + game._roll(reader, '答物主的约') / 3 >= 108)
        c['attending'] = attends
        text = '好，我午后去食堂等。要是三点还没见到，我就先回班上。' if attends else '这班我得照看手上的事，不能答应在食堂等。'
        mail(game, reader, c['owner'], text, 'rsvp', c.get('appointment', c['source']))
    if (c.get('attending') and 13*60 <= game.minute < 15*60 and
            c['witnesses'].get(reader) is None):
        if reach(game, reader, TABLE, '等物主带合影来', c.get('appointment', c['source'])):
            c['waitedAtTable'] = True
    elif c.get('waitedAtTable') and game.minute >= 15*60 and not c['witnesses'].get(reader):
        c['waitedAtTable'] = False
        mail(game, reader, c['owner'], '我去过食堂，到三点还是没见到那张合影。我先回班上了。', 'missed', c.get('appointment', c['source']))
        reach(game, reader, ROSTER[reader]['地点'], '回原岗值班', c.get('appointment', c['source']))


def return_due(game, c, holder):
    if holder in c['returnRequests'] or game.day > c['opened']:
        return True
    if game.minute < 16 * 60:
        return False
    if 'returnToday' not in c:
        p = game.people[holder]
        destination = position(holder, ARCHIVE, game.data['mapVersion'])
        distance = len(route(p['route'][-1], destination, game.data['mapVersion'])) - 1
        other_promise = bool(p.get('plan') and p['plan']['due'] == game.day)
        effort = distance + 8 * p['debt'] + (10 if other_promise else 0)
        deadline = '交班前' in game.data['log'][int(c['request'][1:])-1]['text']
        capacity = p['energy'] + (10 if deadline else 0) - (14 if not available(game, holder) else 0)
        on_time = capacity >= effort + 12
        if abs(capacity - effort - 12) <= 15:
            choices = {True:'今天先绕去归还原件', False:'写信跟保管人商量明早归还'}
            on_time = choose(game, holder, '安排合影归还', choices, on_time)
        c['returnToday'] = on_time
        if not on_time:
            e = mail(game, holder, c['keeper'], '我这班腾不出再上楼的空当。原件还在我手里，我打算明早送到收件柜。', 'delayed', c['last'])
            c['delaySource'] = e['id']
    return c['returnToday']


def report_return(game, case, courier, returned):
    request = game.data['log'][int(case['returnRequests'].pop(courier)[1:])-1]
    if request['kind'] != 'letter':
        return
    text = f'我在第{returned["day"]}天{returned["time"]}把照片放进了收件柜。'
    receipt = mail(game, courier, request['from'], text, 'returned', returned['id'])
    receipt['replyTo'] = request['id']
    if request['from'] == case['keeper'] and case.get('awaitingReceipt'):
        news = mail(game, case['keeper'], MAYOR, f'{courier}来信说，原件已经放进收件柜。交班时我会再核一次。', 'return_news', receipt['id'])
        news['replyTo'] = case.pop('awaitingReceipt')


def tick(game):
    c = game.data.get('archiveLoan')
    if not c:
        return
    if not c['holder'] and c['returnRequests']:
        for name, source in list(c['returnRequests'].items()):
            request = game.data['log'][int(source[1:])-1]
            if (request['day'], request['time']) >= (game.day, game.time) or not available(game, name):
                continue
            own_return = next((e for e in reversed(game.data['log']) if e.get('archiveAct') == 'return' and e['from'] == name), None)
            if own_return:
                report_return(game, c, name, own_return)
    if c['stage'] == 'closed' and (not c['holder'] or game.starting_opening == 'archive'):
        return
    day, minute, stage = game.day, game.minute, c['stage']
    keeper, reader = c['keeper'], c['reader']
    if day == c['opened']:
        keep_appointment(game, c)
        if 12*60 <= minute < 16*60 and stage in ('filed', 'reconsider'):
            decide(game, c)
        elif stage in ('invite','send') and minute >= 12*60+15:
            answer_request(game, c)
        elif stage == 'checking' and minute < 16*60:
            answer_check(game, c)
        elif stage == 'visit' and c['holder'] is None and minute < 17*60:
            if meet(game, reader, keeper, ARCHIVE, '在柜边辨认合影', c['last']):
                c['last'] = witness(game, c, 'view', reader, keeper, f'{reader}在柜边看过原件，指出左边是旧邻居，但没法确认年份。', c['last'])
                c['stage'] = 'seen'
        elif stage == 'collect' and minute < 17*60 and c['holder'] is None:
            peer = c['peer']
            if meet(game, peer, keeper, ARCHIVE, '在柜边办理交接', c['last']):
                c['last'] = witness(game, c, 'pickup', keeper, peer, f'{keeper}打开柜门，把原件交给{peer}。', c['last'])
                c.update(holder=peer, stage='carrying')
        elif (stage == 'carrying' and minute < 16*60 and c['peer'] not in c['returnRequests']
              and reach(game, c['peer'], TABLE, '带原件来食堂', c['last'])
              and game.people[reader]['place'] == TABLE and available(game, reader)
              and (walk := keepsakes.approach(game, c['peer'], reader))):
            keepsakes.walk_up(game, walk)
            peer = c['peer']
            c['last'] = witness(game, c, 'view', reader, peer, f'{peer}在食堂出示原件。{reader}认得左边的旧邻居，说不准年份。', c['last'])
            c['stage'] = 'seen'
    holder = c['holder']
    if holder and return_due(game, c, holder) and reach(game, holder, ARCHIVE, '归还合影', c['last']):
        c['last'] = witness(game, c, 'return', holder, holder, f'{holder}把原件放回档案室收件柜。', c['last'])
        c.update(holder=None, stage='returned')
        if holder in c['returnRequests']:
            report_return(game, c, holder, game.data['log'][int(c['last'][1:])-1])
    if day == c['opened'] + 1 and minute >= 9*60 and not c.get('followupDone'):
        followup(game, c)
    if 17*60 <= minute < 18*60:
        reach(game, keeper, ARCHIVE, '回档案室清点原件', c['source'])
    if minute == 18*60 and c.get('countDay') != day:
        text = '交班清点：合影原件在档案柜里。' if not c['holder'] else '交班清点：档案柜里没有合影原件，我还要追查去向。'
        if c['holder'] and c.get('delaySource'):
            note = game.data['log'][int(c['delaySource'][1:])-1]
            promised = '明早' if day == note['day'] else f'第{note["day"] + 1}天早上'
            text = f'交班清点时柜里没见到原件。{note["from"]}来信说会在{promised}送回，送达还待核实。'
        if game.people[keeper]['place'] != ARCHIVE:
            text = f'我还在{game.people[keeper]["place"]}，这次交班没能亲自清点档案柜。'
        report = mail(game, keeper, MAYOR, text, 'inventory')
        if game.people[keeper]['place'] == ARCHIVE:
            report['cabinetCount'] = 'present' if not c['holder'] else 'absent'
        c['countDay'] = day
        if day > c['opened']:
            c['stage'] = 'overdue' if c['holder'] else 'closed'
            if game.starting_opening == 'archive':
                game.data['outcome'] = dict(won=True, title='合影交班结束', text=text+' 可以翻开地堡秘闻，或回到昨天换个决定。')


def reply(game, name, message, thread):
    c = game.data.get('archiveLoan')
    if not c:
        return None
    text = message['text'].strip()
    related = re.search(r'原件|合影|照片|相片|底片|保管柜', text)
    if not related and not any(e.get('archiveAct') for e in thread):
        return None
    source = message['source']
    keeper = c['keeper']
    clarification = next((e for e in thread if e.get('archiveAct') == 'verify' and e['from'] == name), None)
    if clarification and clarification.get('otherSource') and re.search(r'哪两|哪几|矛盾|为什么|冲突|哪.{0,3}封', text):
        job = game.data['log'][int(clarification['because'][1:])-1]
        counter = game.data['log'][int(clarification['otherSource'][1:])-1]
        return (f'{job["from"]}给我的委托是：“{job["text"]}” 我还读到{counter["from"]}的交代：“{counter["text"]}”',
                clarification['id'])
    request = direct_request(text)
    policy = policy_in(text) if request else None
    if (request and not policy and clarification and c['stage'] == 'checking'
            and c.get('check', {}).get('asked') == clarification['id']):
        policy = answer_to_permission(text)
    if request and name == keeper and not policy and c['stage'] == 'ask' and any(e.get('archiveAct') == 'request' for e in thread):
        policy = answer_to_permission(text)
    if policy:
        event = game._event('action', name, name, f'拆开市长的私信：“{text}”', private=True,
                            archiveAct='read_mail', because=source)
        c.setdefault('mailRead', {})[source] = event['id']
        if game.day != c['opened'] or game.hour >= 16:
            game.data['log'][int(source[1:])-1]['archiveAct'] = 'late_instruction'
            return f'我在第{game.day}天{game.time}读到这封信。当天的外借安排已经截止。', source
    if policy and name != keeper and game.day == c['opened'] and game.hour < 16:
        game.data['log'][int(source[1:])-1]['archiveAct'] = 'instruction'
        learn_policy(game, c, name, policy, source, '私信')
        return f'我收到你单独写给我的这句：“{text}”', source
    if policy and name == keeper:
        apply_instruction(game, c, policy, source)
        return f'你写给我的是：“{text}” 到交班我再给你报柜里的情况。', source
    no_return = re.search(r'(?:别|不要|不用|暂不|不必).{0,10}(?:归还|送回|还回|拿回|取回)', request)
    if request and not no_return and re.search(r'(?:请|把|麻烦|能不能|可以).{0,16}(归还|还回|送回|取回|拿回来)|退还原件', request):
        if c['holder'] == name:
            c['returnRequests'][name] = source
            return '原件在我手上，我得腾出手送回去。送到了再给你写。', source
        custody = latest_loan_record(game, name) if name == keeper else None
        if custody and custody.get('archiveAct') == 'pickup':
            peer = custody['to']
            e = mail(game, name, peer, '市长来催，请把照片原件送回档案室。', 'recall', source)
            c['returnRequests'][peer] = e['id']
            if re.search(r'告诉我|给我.{0,3}(回信|回音|收据)|通知我|回我', text):
                c['awaitingReceipt'] = source
            return f'我已写信给{peer}催还，送到以后才能清点。', e['id']
    return testimony(game, c, name, text, source)


def followup(game, c):
    reader = c['reader']
    view_id = c['witnesses'].get(reader)
    if not view_id:
        c['followupDone'] = True
        return
    if not available(game, reader) and game.hour < 16:
        return
    c['followupDone'] = True
    p = game.people[reader]
    if not available(game, reader):
        return
    candidates = [c['owner'], MAYOR, reader]
    def score(n):
        if n == reader:
            return (100 - p['energy']) / 2 + 25 + game._roll(n, '把认人结果留在心里') / 3
        familiarity = p['trust'].get(n, 50) + (8 if n == c['owner'] else 0)
        return familiarity + game._roll(n, '给谁写认人结果') / 3
    target = max(candidates, key=score)
    if target != reader:
        mail(game, reader, target, '昨天我亲眼看见合影上的旧邻居。年份我记不清，别把我认得人写成确认了日期。', 'followup', view_id)
