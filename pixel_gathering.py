"""An open evening table advertised on a real board; each participant needs a source."""
import re

from pixel_society import ON_DUTY, WISHES, requested_day
from pixel_space import position
from pixel_table_talk import share_experience
from memory import shorten


ROOMS = {wish[1]: key for key, wish in WISHES.items()}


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
    if type(day) != int or not (game.day <= day <= min(9, game.day + 1)) or (day == game.day and game.hour >= 19):
        raise ValueError('请选择今天或明天尚未开始的19时碰头。任期最后一晚18时交班。')
    if any(t['day'] == day and t['place'] == place for t in game.data['tables']):
        raise ValueError('这张桌子当晚已有约，可以另选地点或日期。')
    return dict(day=day, place=place)


def register(game, invitation, poster, agenda):
    poster['gathering'] = dict(invitation)
    game.data['tables'].append(dict(**invitation, source=poster['id'], agenda=agenda, shared={}, finished=False))


def read_and_relay(game, name, poster):
    table = next((t for t in game.data['tables'] if t['source'] == poster['id']), None)
    if not table or table['finished'] or name in table['shared']:
        return
    p = game.people[name]
    preference = ROOMS[table['place']]
    friends = [n for n in set(p['contacts']) | set(p['trust']) if n in game.people and n != name]
    if not friends or p['energy'] < 42 or p['wish'] != preference and game._roll(name, '替晚桌带话') >= 25:
        return
    # A familiar person once met on the road or known by name; no access to their inbox.
    friend = max(friends, key=lambda n: (p['trust'].get(n, 48), p['contacts'].get(n, 0), n))
    if p['trust'].get(friend, 48) < 48:
        return
    mail = game._letter(name, friend, '我刚在' + p['place'] + '看见市长贴的这张，你要去吗？' + poster['text'],
                        'table_invite', because=poster['id'])
    table['shared'][name] = mail['id']


def hours(game):
    return (19,) if any(t['day'] == game.day and not t['finished'] for t in game.data['tables']) else ()


def is_invitation(game, note, table, shared):
    if note['tag'] == 'notice':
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


def inclination(game, name, table, note):
    p = game.people[name]
    if p['shift'] in ON_DUTY or p['energy'] < 34:
        return None
    source = game.data['log'][int(note['source'][1:]) - 1]
    sender = source['from']
    floor = position(name, table['place'])['floor']
    travel = abs(p['route'][-1]['floor'] - floor) * 7
    appetite = 20 if p['wish'] == ROOMS[table['place']] else 0
    dinner = game.data['dinner']
    has_date = p['plan'] or (dinner and dinner['day'] == game.day and dinner['state'] == 'accepted'
                             and name in (dinner['host'], dinner['guest']))
    return (p['energy'] - 40 + (p['trust'].get(sender, 48) - 45) + appetite - travel
            - p['debt'] * 5 - (18 if has_date else 0) - game._roll(name, '晚桌' + table['place']) // 2)


def meet(game):
    active = [t for t in game.data['tables'] if t['day'] == game.day and not t['finished']]
    if not active:
        return
    groups = {t['source']: [] for t in active}
    for name, p in game.people.items():
        candidates = []
        for t in active:
            note = evidence(game, p, t)
            score = inclination(game, name, t, note) if note else None
            if score is not None and score >= 0:
                candidates.append((score, t['source'], t, note))
        if not candidates:
            continue
        _, source, table, note = max(candidates, key=lambda c: (c[0], c[1]))
        game._move(name, table['place'], '下班来赴公开碰头')
        proof = game._action(name, f"到{table['place']}赴约，在桌边签下自己的名字。", 'table_arrival')
        proof.update(tableAction='arrive', because=note['source'], posting=source)
        groups[source].append(name)
    for table in active:
        people = groups[table['source']]
        table['finished'] = True
        if not people:
            continue
        # All signers can see the same sheet in the room. Only send it to the mayor
        # if someone present volunteers; otherwise that record stays between them.
        sheet = game._event('action', people[0], '', '晚桌签到：' + '、'.join(people) + '。', place=table['place'],
                            tableAction='sheet', because=table['source'], signers=list(people))
        for name in people:
            game._remember(name, 'table_sheet', sheet['text'], sheet['id'])
        if len(people) >= 2:
            share_experience(game, people, sheet, table.get('agenda', game.data['log'][int(table['source'][1:])-1]['text']))
        carriers = [n for n in people if game.people[n]['trust'].get('市长', 50) >= 40
                    and ('书面' in game.people[n]['priority'] or game._roll(n, '送晚桌回条') < 22)]
        if carriers:
            carrier = max(carriers, key=lambda n: (game.people[n]['trust'].get('市长', 50), n))
            game._letter(carrier, '市长', f"今晚我去了{table['place']}。抄给你我亲眼见的签到页："
                         + '、'.join(people) + '。', 'table_receipt', because=sheet['id'])


def query(game, person, question):
    if not re.search(r'碰头|晚桌|聚会|碰面会', question) or not re.search(r'[?？]|有谁|哪些人|谁来|谁去|去了没|谁告诉|说了什么', question):
        return None
    day = requested_day(question, game.day)
    notes = [m for m in person['memory'] if day is None or m['day'] == day]
    asking_source = re.search(r'谁(?:告诉|邀请|捎话|转告)|亲眼(?:看|读)|听谁|托话|怎么知道|在哪.*(?:看见|读到)|通告.*(?:怎么说|写了什么)', question)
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
            if note['tag'] == 'notice':
                return moment + '我亲眼读的。' + shorten(note['text'], 120)
            if note['tag'] == 'table_invite':
                return moment + '是' + original['from'] + '写私信告诉我的。'
            return moment + '是' + original['from'] + '当面转述的。'
        first = known[0]
        reply = describe(first)
        direct = next((n for n in known if n['tag'] == 'notice'), None)
        if direct and direct is not first:
            reply += '后来' + describe(direct)
        elif first['tag'] != 'notice' and not direct:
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
        return '我记得这张邀请：' + shorten(note['text'], 120) + '。我手里没有你问的那段现场记录。', note['source']
    return '我自己的簿子里没有这张晚桌的现场记录。', None
