"""An open evening table advertised on a real board; each participant needs a source."""
import re

from bunker.pixel import invite_choice as pixel_invite_choice

from bunker.pixel.society import ON_DUTY, WISHES, requested_day
from bunker.pixel.space import position
from bunker.pixel.table_talk import share_experience
from bunker.pixel.pursuits import PROFILES, SAMPLES, technique
from bunker.agents.memory import shorten, terms


ROOMS = {wish[1]: key for key, wish in WISHES.items()}
# A usable sample needs the right material. A knot needs cord, and a half-step
# mark needs a graduated strip or drawing. The other techniques use paper.
SAMPLE_MEDIA = {
    '编结': {'编结'}, '量线': {'量线','绘图'},
    '绘图': {'绘图','量线','留样','归类'}, '留样': {'绘图','量线','留样','编目','归类'},
    '编目': {'绘图','留样','编目','归类'}, '归类': {'绘图','留样','编目','归类'},
}


def invitation_in_text(game, text):
    # Inspect a single complete, direct invitation. Keep quoted reports and
    # cancellations as ordinary notices so a reader never creates an accidental event.
    if re.search(r'听说|据说|传闻|取消|暂缓|不要|别来|不用来|不会|是不是|也许|假如|如果|[？?“「『"]', text):
        return None
    places = [place for place in ROOMS if place in text]
    days = re.findall(r'今天|今晚|今夜|明天|明晚|明夜|第[0-9]{1,2}天', text)
    if len(places) != 1 or len(days) != 1 or not re.search(r'碰头|碰面|聚会|座谈|见面|来聊聊', text):
        return None
    if not re.search(r'(?<![0-9])19[:：]00(?![0-9])|十九[点时](?!半|[0-9])|(?:晚[上间]?|夜里|今夜|明夜)[七7]点(?:整)?(?!半|[0-9一二三四五六七八九十])', text):
        return None
    if not re.search(r'邀请|欢迎|大家|请(?:来|到|在|各位)|愿意来的|想来的|愿来的', text):
        return None
    day = int(days[0][1:-1]) if days[0].startswith('第') else game.day + int(days[0].startswith('明'))
    return dict(place=places[0], day=day)


def validate(game, invitation):
    if not isinstance(invitation, dict):
        raise ValueError('请选择碰头的日期和地点。')
    day, place = invitation.get('day'), invitation.get('place')
    if not isinstance(place, str) or place not in ROOMS:
        raise ValueError('这处地点没有晚间开放的桌子。')
    if type(day) != int or not (game.day <= day <= min(game.term_days - 1, game.day + 1)) or (day == game.day and game.hour >= 19):
        raise ValueError('请选择今天或明天尚未开始的19时碰头。任期最后一晚18时交班。')
    if any(t['day'] == day and t['place'] == place for t in game.data['tables']):
        raise ValueError('这张桌子当晚已有约，可以另选地点或日期。')
    return dict(day=day, place=place)


def register(game, invitation, poster, agenda):
    poster['gathering'] = dict(invitation)
    table = dict(**invitation, source=poster['id'], agenda=agenda, shared={}, finished=False)
    game.data['tables'].append(table)
    return table


def visit_boards(game, boards):
    # All invitations made on the way to lunch are already in the participants'
    # notebooks. Only now can someone pin a new invitation to the board.
    if game.day >= game.term_days:
        return
    groups = {}
    for name, person in game.people.items():
        if person['place'] in boards:
            groups.setdefault(person['place'], []).append(name)
    for group in groups.values():
        offer_work_table(game, group)


def offer_work_table(game, group):
    tables = game.data['tables']
    dinner = game.data['dinner'] or {}
    for name in group:
        p = game.people[name]
        card = p['pursuit']
        if not (card.get('made') and card.get('feedback') and card.get('revised')):
            continue
        if (
            p['route'][0] == p['route'][-1]
            or p['energy'] < 50
            or p['debt']
            or p['plan']
            or dinner.get('day') == game.day
            and dinner.get('state') == 'accepted'
            and name in (dinner['host'], dinner['guest'])
        ):
            continue
        review = game.data['log'][int(card['revised'][1:]) - 1]
        feedback = card['feedback']
        if (
            review.get('socialAction') != 'reviewed_pattern'
            or review['day'] >= game.day
            or review.get('because') != feedback['source']
            or p['trust'].get(feedback['maker'], 48) < 48
        ):
            continue
        if any(
            m['tag'] in ('table_poster', 'table_hosted') and m['day'] >= game.day - 1 for m in p['memory']
        ):
            continue
        profile = PROFILES[name]
        room = '下层工具间' if profile['做法'] in ('编结', '留样', '量线') else '上层资料室'
        if any(
            t.get('sample') == card['made']
            or t['day'] == game.day
            and (t['place'] == room or t.get('board') == p['place'])
            for t in tables
        ):
            continue
        reason = f"我把关于{profile['对象']}的样卡补核过一次，想再找个不同岗位的人亲手试试。"
        intent = game._event(
            'decision', name, '', reason, place=p['place'], tableAction='organize', because=review['id']
        )
        game._remember(name, 'table_host_reason', reason, intent['id'])
        subject = f"我带自己做的{SAMPLES[profile['做法']]}，想找人一起试试怎么记{profile['对象']}。"
        post = game._post(name, f'今晚19:00在{room}碰头。{subject}愿意的可以带自己的小样来。', 'table_poster')
        post.update(postedAt=p['place'], to=p['place'])
        t = register(game, dict(day=game.day, place=room), post, subject)
        t.update(host=name, sample=card['made'], board=p['place'])
        p['heard'].append(post['id'])
        game._remember(name, 'table_hosted', f"我在{p['place']}亲手贴上了邀请。{post['text']}", post['id'])
        for reader in group:
            if reader != name:
                game._read_board(reader)
        return


def read_and_relay(game, name, poster):
    table = next((t for t in game.data['tables'] if t['source'] == poster['id']), None)
    if not table or table['finished'] or name in table['shared']:
        return
    p = game.people[name]
    preference = ROOMS[table['place']]
    friends = [n for n in set(p['contacts']) | set(p['trust']) if n in game.people and n != name]
    if table.get('host'):
        friends = [n for n in friends if n != table['host'] and game.people[n]['place'] != p['place']]
    if not friends or p['energy'] < 42 or p['wish'] != preference and game._roll(name, '替晚桌带话') >= 25:
        return
    # A familiar person once met on the road or known by name; no access to their inbox.
    friend = max(friends, key=lambda n: (p['trust'].get(n, 48), p['contacts'].get(n, 0), n))
    if p['trust'].get(friend, 48) < 48:
        return
    mail = game._letter(name, friend, '我刚在' + p['place'] + '看见' + poster['from'] + '贴的这张，你要去吗？' + poster['text'],
                        'table_invite', because=poster['id'])
    table['shared'][name] = mail['id']


def hours(game):
    return (19,) if any(t['day'] == game.day and not t['finished'] for t in game.data['tables']) else ()


def is_invitation(game, note, table, shared):
    if note['tag'] in ('notice','table_hosted','table_poster'):
        return note['source'] == table['source']
    if note['tag'] == 'table_invite':
        return note['source'] in shared
    if note['tag'] == 'notice_relay':
        source = game.data['log'][int(note['source'][1:]) - 1]
        return (source.get('because') == table['source'] and table['place'] in note['text']
                and bool(re.search(r'19[:：]00|十九[点时]|晚[上间]?[七7]点', note['text'])))
    return False


def evidence(game, person, table):
    shared = set(table['shared'].values())
    return next((n for n in reversed(person['memory']) if is_invitation(game, n, table, shared)), None)


def consider(game, name, table, note):
    p = game.people[name]
    source = game.data['log'][int(note['source'][1:]) - 1]
    floors = abs(p['route'][-1]['floor'] - position(name, table['place'])['floor'])
    interest = p['wish'] == ROOMS[table['place']]
    host = table.get('host')
    familiar = False
    if host:
        cfg = PROFILES[name]
        advertised = PROFILES[host]['做法']
        familiar = (p['trust'].get(host,0) >= 58 or p['contacts'].get(host,-5) >= game.day-3
                    or (p['pursuit'].get('sample') or {}).get('maker') == host)
        interest = (name == host or cfg['做法'] == advertised or
                    cfg['做法'] in SAMPLE_MEDIA[advertised] and cfg['习惯'] in ('看样','互校') and bool(p['pursuit'].get('made')))
    dinner = game.data['dinner']
    has_date = bool(p['plan'] or (dinner and dinner['day'] == game.day and dinner['state'] == 'accepted'
                                  and name in (dinner['host'], dinner['guest'])))
    trust = p['trust'].get(source['from'], 48)
    details = dict(place=p['place'], shift=p['shift'], energy=p['energy'], debt=p['debt'], floors=floors,
                   trust=trust, otherPlans=has_date, personalInterest=interest)
    if p['shift'] in ON_DUTY:
        return None, details, f"我还要{p['shift']}，这趟离不开。"
    if p['energy'] < 34:
        return None, details, f"我只剩{p['energy']}精力，走不动这一趟。"
    if host:
        details['knowsHost'] = familiar
        if not interest and not familiar and (floors or has_date):
            return None, details, f"我今晚没打算拿活去对这份{SAMPLES[advertised]}，跟{host}最近也没来往。"
    score = (p['energy'] - 40 + trust - 45 + 20 * interest - floors * 7
             - p['debt'] * 5 - 18 * has_date - game._roll(name, '晚桌' + table['place'], hour=19) // 2)
    facts = [f"我还有{p['energy']}精力"]
    if name == host:
        facts.append('这张桌是我自己约的')
    elif familiar:
        facts.append(f"我跟{host}有些交情")
    if floors:
        facts.append(f'从这里要跨{floors}层')
    if p['debt']:
        facts.append(f"欠休簿上还有{p['debt']}班")
    if has_date:
        facts.append('今晚还约了别人')
    if interest:
        facts.append('也正想去这张桌边坐坐')
    return score, details, '，'.join(facts) + '。'


def pack_for_table(game, name, table, note, departure):
    if table.get('host'):
        return
    person = game.people[name]
    made = person['pursuit'].get('made')
    if not made:
        return
    invitation = note['text']
    if not re.search(r'带来|带上|带一|请带|来.*展示|拿给.*看',invitation) or re.search(r'不要带|不用带|别带|不必带', invitation):
        return
    cfg = PROFILES[name]
    sample = SAMPLES[cfg['做法']]
    overlap = {w for w in terms(cfg['对象']) & terms(invitation) if len(w)>=2}
    medium = sample[:2] in invitation
    if not overlap and not medium:
        return
    # A guest may arrive empty-handed. Familiar material, energy and their own
    # habits matter; no visitor can bring another person's sample by name.
    willingness = person['energy'] - 30 - 7*person['debt'] + 8*min(3,len(overlap)) + 12*medium
    if willingness <= game._roll(name,'带样品'+table['source']):
        return
    proof = game._event('decision',name,'',f'这桌提到了{cfg["对象"]}。我把自己的{sample}夹在随身簿里，到了再看是否摊给人看。',
                        tableAction='pack_sample',place=person['place'],because=made,invitation=note['source'],
                        departure=departure['id'])
    game._remember(name,'packed_sample',proof['text'],proof['id'])
    table.setdefault('carried',{})[name] = dict(packed=proof['id'],sample=made,relevance=len(overlap)+medium)


def plan_departure(game):
    active = [t for t in game.data['tables'] if t['day'] == game.day and not t['finished']]
    groups = {t['source']: [] for t in active}
    if not active:
        return groups
    for name, person in game.people.items():
        known = []
        for t in active:
            shared = set(t['shared'].values())
            notes = [n for n in person['memory'] if is_invitation(game,n,t,shared)]
            if notes:
                known.append((t,notes))
        by_place = {t['place']:(t,notes[-1]) for t,notes in known}
        requests = pixel_invite_choice.read(game,name,known)
        for place, request in requests.items():
            if place not in by_place and request['named']:
                note = next(m for m in person['memory'] if m['source'] == request['source'])
                by_place[place] = (dict(place=place, source=request['source'], visitOnly=True),note)
        options = []
        for table, note in by_place.values():
            place = table['place']
            score, inputs, reason = consider(game, name, table, note)
            request = requests.get(place)
            if request:
                inputs['addressedInvitation'] = request
                if request['named']:
                    reason += f"我收到的邀请点了我的名字，请我去{place}。"
                    adjustment = max(-16, min(28, request['trust'] - 30))
                else:
                    reason += '这张邀请只点了别人。'
                    adjustment = -20
                if score is not None:
                    score += adjustment
            options.append((score, table, note, inputs, reason))
        winner, method = pixel_invite_choice.choose(game, name, options, requests)
        for score, table, note, inputs, reason in options:
            place = table['place']
            attending = place == winner
            named_elsewhere = [where for where,r in requests.items() if r['named'] and where != place]
            if attending and named_elsewhere:
                reason += '我也读到了点我去' + '、'.join(named_elsewhere) + '的邀请。'
            decision = '我打算赴约。' if attending else (f'我选了{winner}。' if winner else '这次我不去。')
            text = f"出发前我在{inputs['place']}。{reason}{decision}"
            proof = game._event('decision', name, '', text, place=inputs['place'], tableAction='attendance_choice',
                                because=note['source'], considered=inputs, attending=attending, posting=table['source'],
                                destination=place, choiceMethod=method)
            game._remember(name, 'table_departure', text, proof['id'])
            if attending:
                destination = next((t for t in active if t['place'] == place), None)
                if destination is None:
                    groups.setdefault('visits', []).append((name,place,proof['id']))
                else:
                    groups[destination['source']].append((name, note['source']))
                if not table.get('visitOnly'):
                    pack_for_table(game,name,table,note,proof)
    return groups


def compare_samples(game, table, sheet, people, guest=None):
    host = guest or table['host']
    sample = table['carried'][guest]['sample'] if guest else table['sample']
    if host not in people:
        return
    listeners = [n for n in people if n != host]
    if not listeners:
        return
    profile = PROFILES[host]
    method = technique(host)
    willing = []
    for n in listeners:
        q, cfg = game.people[n], PROFILES[n]
        card = q['pursuit']
        if cfg['做法'] not in SAMPLE_MEDIA[profile['做法']]:
            continue
        if not card.get('made') or card.get('tableTrial') or q['energy'] < 40 or q['debt'] > 1:
            continue
        prior = card.get('sample') or {}
        if method in (technique(n), prior.get('technique')) or prior and not card.get('revised'):
            continue
        knows_host = host in q['trust'] or host in q['contacts']
        if cfg['习惯'] == '自验' and not knows_host and cfg['做法'] != profile['做法']:
            continue
        willing.append((cfg['做法'] == profile['做法'], cfg['习惯'] == '看样', q['trust'].get(host, 48), n))
    other = max(willing)[-1] if willing else listeners[0]
    text = f"这是我自己做的{SAMPLES[profile['做法']]}，记的是{profile['对象']}。你看，我{method}。"
    demo = game._talk(host, other, text, 'table_talk')
    demo.update(
        tableAction='account',
        technique=method,
        audience=people.copy(),
        sheet=sheet['id'],
        because=sample,
        backend='本地规则',
    )
    if guest:
        demo['carriedFrom'] = table['carried'][guest]['packed']
    for n in listeners:
        game.people[n]['contacts'][host] = game.day
        if n != other:
            game._remember(n, 'table_talk', f'{host}在桌上展示了自己的样品。{text}', demo['id'])
    if not willing:
        return
    work = game.people[other]['pursuit']
    text = f"我把你刚才做的那一步画在自己的纸上了，原样还给你。下个空班拿我的{SAMPLES[PROFILES[other]['做法']]}试一遍，再给你回信。"
    slip = game._talk(other, host, text, 'table_trial')
    slip.update(tableAction='take_sample', because=demo['id'], sheet=sheet['id'])
    game.people[host]['contacts'][other] = game.day
    work['tableTrial'] = dict(maker=host, source=slip['id'], day=game.day, technique=method)


def meet(game, groups):
    for name, place, source in groups.get('visits', []):
        if game.people[name]['shift'] not in ON_DUTY:
            game._move(name, place, '按收到的口信去找晚桌')
            proof = game._action(name, f'我照口信到了{place}，这里今晚没开碰头桌。', 'table_visit')
            proof.update(tableAction='visit_empty', because=source)
    for table in game.data['tables']:
        if table['source'] not in groups:
            continue
        people = []
        for name, source in groups[table['source']]:
            if game.people[name]['shift'] in ON_DUTY:
                continue
            game._move(name, table['place'], '下班来赴公开碰头')
            proof = game._action(name, f"到{table['place']}赴约，在桌边签下自己的名字。", 'table_arrival')
            proof.update(tableAction='arrive', because=source, posting=table['source'])
            people.append(name)
        table['finished'] = True
        if not people:
            continue
        # All signers can see the same sheet in the room. Only send it to the mayor
        # if someone present volunteers; otherwise that record stays between them.
        sheet = game._event('action', people[0], '', '晚桌签到：' + '、'.join(people) + '。', place=table['place'],
                            tableAction='sheet', because=table['source'], signers=list(people))
        for name in people:
            game._remember(name, 'table_sheet', sheet['text'], sheet['id'])
        if table.get('host'):
            compare_samples(game,table,sheet,people)
        elif len(people) >= 2:
            carried = table.get('carried',{})
            willing = [n for n in people if n in carried and game.people[n]['energy'] >= 36
                       and any(game.people[n]['trust'].get(o,48) >= 45 for o in people if o!=n)]
            if willing:
                speaker = max(willing,key=lambda n:(carried[n]['relevance'],game._roll(n,'桌边展示')))
                compare_samples(game,table,sheet,people,guest=speaker)
            else:
                share_experience(game, people, sheet, table.get('agenda', game.data['log'][int(table['source'][1:])-1]['text']))
        carriers = [n for n in people if game.people[n]['trust'].get('市长', 50) >= 40
                    and ('书面' in game.people[n]['priority'] or game._roll(n, '送晚桌回条') < 22)]
        if carriers:
            carrier = max(carriers, key=lambda n: (game.people[n]['trust'].get('市长', 50), n))
            game._letter(carrier, '市长', f"今晚我去了{table['place']}。抄给你我亲眼见的签到页："
                         + '、'.join(people) + '。', 'table_receipt', because=sheet['id'], tableReceipt=True)


def trial_answer(game, person, question):
    # “昨天晚桌拿的样纸，后来试过吗” dates the handoff. A later test or
    # letter still belongs to that paper, even when it took another shift.
    parts = re.split(r'晚桌|碰头|聚会|碰面会|散席', question, maxsplit=1)
    table_day = requested_day(parts[0], game.day)
    work_day = requested_day(parts[-1], game.day)
    named = {n for n in game.people if n in question}
    prefix = {
        'table_trial_used': '我亲手试过。',
        'table_trial_reply': '我收到的是对方的试用回信。',
        'table_trial': '我当时记下的是取样和试用约定。',
    }

    def event(source):
        return game.data['log'][int(source[1:]) - 1]

    for note in reversed(person['memory']):
        if note['tag'] not in prefix:
            continue
        item = event(note['source'])
        if note['tag'] == 'table_trial_reply':
            item = event(item['because'])
        work = item
        slip = event(work['because']) if work.get('tableAction') == 'use_sample' else work
        if not named.issubset({slip['from'], slip['to']}):
            continue
        if table_day is not None and slip['day'] != table_day:
            continue
        if work_day is not None and work['day'] != work_day:
            continue
        return prefix[note['tag']] + note['text'], note['source']
    return '关于这张样纸，我没有本人取样、实际试用或收到试用回信的记录。', None


def query(game, person, question):
    room = next((room for room in ROOMS if room in question or room[2:] in question), None)
    sample_question = bool(re.search(r'样页|索引|样卡|纸样|样品|绳样|刻度条|手绘图', question))
    demonstration = sample_question and re.search(r'展示|摊开|拿出来|拿给|当场.*给.*看',question)
    why = re.search(r'为什么|为何|怎么选|什么原因|怎么没去|怎么会去|怎么决定|如何权衡|怎么想的|什么让你|怎么取舍', question)
    if not (re.search(r'碰头|晚桌|聚会|碰面会|散席', question) or room and (demonstration or why)) or not re.search(r'[?？]|有谁|哪些人|谁来|谁去|去了没|谁告诉|说了什么', question):
        return None
    day = requested_day(question, game.day)
    notes = [m for m in person['memory'] if day is None or m['day'] == day]
    if demonstration:
        asker = next(n for n,p in game.people.items() if p is person)
        named = [n for n in game.people if n in question and n != asker]
        who = named[0] if len(named) == 1 else asker
        shown = [m for m in notes if m['tag']=='table_talk' and (not room or m['place']==room)]
        for m in reversed(shown):
            e = game.data['log'][int(m['source'][1:])-1]
            if e['from']==who and e.get('technique'):
                return f"第{e['day']}天在{e['place']}，我亲历了这次展示。{e['from']}说：“{e['text']}”",e['id']
        sheet = next((m for m in reversed(notes) if m['tag']=='table_sheet' and (not room or m['place']==room)),None)
        if sheet:
            return f"我到{sheet['place']}签过到。这张签到页能核实我到场，我手里没有{who}当晚展示样品的记录。",sheet['source']
        return '我手里没有这桌当场展示样品的记录。',None
    if re.search(r'为什么.*(?:召集|组|办|贴)|为何.*(?:召集|组|办|贴)', question):
        named = {n for n in game.people if n in question}
        prior = next((m for m in reversed(notes) if m['tag']=='table_host_reason'
                      and (not named or game.data['log'][int(m['source'][1:])-1]['from'] in named)),None)
        if prior:
            return prior['text'],prior['source']
        for table in reversed(game.data['tables']):
            if not table.get('host') or named and table['host'] not in named or day is not None and table['day'] != day:
                continue
            known = evidence(game, person, table)
            if known:
                return f"我自己记到的是这张邀请。{shorten(known['text'],124)}对方私下怎么想，我没有亲历。", known['source']
        return '我自己没有办这桌或收到那张邀请的记录。', None
    if (re.search(r'散席.*(?:拿走|取走|拿了|拿到)',question) or re.search(r'样纸|纸样|小样|样卡|样品|照样|拿样|晚桌带回',question)) and re.search(r'试|样纸|纸样|照样|拿样|拿走|取走|用|照着',question):
        return trial_answer(game,person,question)
    if why:
        options = []
        for note in notes:
            if note['tag'] == 'table_departure':
                event = game.data['log'][int(note['source'][1:]) - 1]
                place = event.get('destination')
                if not place:
                    place = next((t['place'] for t in game.data['tables'] if t['source'] == event['posting']), None)
                if not room or room == place:
                    options.append(note)
        if options:
            latest = options[-1]
            return latest['text'], latest['source']
    asking_source = re.search(r'谁(?:告诉|邀请|捎话|转告)|亲眼(?:看|读)|听谁|托话|怎么知道|从哪[里儿]?知道|在哪.*(?:看见|读到)|通告.*(?:怎么说|写了什么)', question)
    if asking_source:
        candidates = []
        for table in game.data['tables']:
            if day is not None and table['day'] != day:
                continue
            named_room = next((room for room in ROOMS if room in question), None)
            if named_room and named_room != table['place']:
                continue
            shared = set(table['shared'].values())
            known = [n for n in person['memory'] if is_invitation(game, n, table, shared)]
            if known:
                candidates.append((table, sorted(known, key=lambda n:(n['day'], n['time']))))
        if len(candidates) > 1:
            return '我收过好几桌的邀请，你问的是第几天、哪一张桌子？', None
        if not candidates:
            return '我没有读到或收到这张碰头邀请的记录。', None
        _, known = candidates[0]
        def describe(note):
            original = game.data['log'][int(note['source'][1:]) - 1]
            moment = f"第{note['day']}天{note['time']}"
            if note['tag'] == 'table_hosted':
                return moment + '是我自己到板前贴的邀请。'
            if note['tag'] in ('notice','table_poster'):
                return moment + '我亲眼读的。' + shorten(note['text'], 120)
            if note['tag'] == 'table_invite':
                return moment + '是' + original['from'] + '写私信告诉我的。'
            return moment + '是' + original['from'] + '当面转述的。'
        first = known[0]
        reply = describe(first)
        direct = next((n for n in known if n['tag'] in ('notice','table_poster','table_hosted')), None)
        if direct and direct is not first:
            reply += '后来' + describe(direct)
        elif not direct:
            reply += '我自己没有读过板上那张。'
        return reply, first['source']
    discussion = re.search(r'谈|说了什么|聊|讨论|讲了', question)
    tag = 'table_talk' if discussion else 'table_sheet'
    named_room = next((room for room in ROOMS if room in question), None)
    heard = [m for m in notes if m['tag'] == tag and (not named_room or m['place'] == named_room)]
    if heard:
        note = heard[-1]
        if discussion:
            latest = game.data['log'][int(note['source'][1:]) - 1]
            transcript = []
            for m in heard:
                line = game.data['log'][int(m['source'][1:]) - 1]
                if line.get('sheet') == latest.get('sheet'):
                    transcript.append(line['from'] + '说：“' + line['text'] + '”')
            return f"第{note['day']}天我在{note['place']}听到：" + ' '.join(transcript), note['source']
        return f"第{note['day']}天我自己在桌边，{note['text']}", note['source']
    if discussion:
        sheet = next((m for m in reversed(notes) if m['tag'] == 'table_sheet' and (not named_room or m['place'] == named_room)), None)
        if sheet:
            return f"第{sheet['day']}天我在{sheet['place']}签到。那次我的簿子没记到有人就这个问题发言。", sheet['source']
    seen = [m for m in notes if m['tag'] == 'table_invite'
            or m['tag'] == 'notice' and any(t['source'] == m['source'] for t in game.data['tables'])]
    if seen:
        note = seen[-1]
        return '我记得这张邀请：' + shorten(note['text'], 120).rstrip('。！？!?') + '。我手里没有你问的那段现场记录。', note['source']
    return '我自己的簿子里没有这张晚桌的现场记录。', None
