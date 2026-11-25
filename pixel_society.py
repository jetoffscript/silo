"""居民在路上用自己的见闻相约，约定到点后才能成为履职记录。"""
import re

from memory import shorten, terms
from pixel_equipment import store_finished_lamp
from world import ROSTER


# 生活愿望依据已有工作侧重，不同部门的人也会有共同爱好。
WISHES = {
    'copy': ('想给交接簿留一份自己的抄本', '上层资料室', '把散页抄成两份，一人留一本', '去资料室抄一份交接簿'),
    'meal': ('希望晚班后能同人吃一顿热饭', '中层食堂', '盛了两碗热汤，一起坐下来吃饭', '到食堂煮一锅热汤'),
    'bench': ('想自己会修一盏下班路上用的灯', '下层工具间', '拆灯罩、换灯芯，试亮了手灯', '去工具间把旧手灯修好'),
}
ON_DUTY = ('领钥匙', '加班', '替岗', '清渠', '复测')
DIARY_TAGS = {
    'sent:missed',
    'missed',
    'waited',
    'cover',
    'paid',
    'broken',
    'reliable',
    'received_key',
    'sent:failed_cover',
    'failed_cover',
    'overtime',
    'kept_word',
    'entrusted',
    'missed_copy',
    'waited_exchange',
    'missed_visit',
    'exchange',
}
GRIEVANCES = {'overtime': 2, 'broken': 3, 'paid': -3, 'reliable': -1}
public_topics = {'dry', 'notice', 'worked', 'refusal', 'overtime', 'broken'}


def initialize(name, p):
    pref = p['priority']
    default = {'机械部': 'bench', '农场': 'meal', 'IT部': 'copy'}[ROSTER[name]['部门']]
    key = 'copy' if '书面' in pref else 'meal' if '轮休' in pref else 'bench' if '核对' in pref else default
    p.setdefault('wish', key)
    p.setdefault('wish_progress', 0)
    p.setdefault('last_invited', 0)
    p.setdefault('plan', None)
    p.setdefault('contacts', {})
    if 'diary' not in p:
        p['diary'] = [dict(m) for m in p['memory'] if m['tag'] in DIARY_TAGS][-50:]
    if 'grievance' not in p:
        p['grievance'] = 0
        for m in p['memory']:
            remember_feeling(p, m['tag'])


def remember_feeling(person, tag):
    delta = GRIEVANCES.get(tag)
    if delta:
        person['grievance'] = min(12, max(0, person['grievance'] + delta))


def departure_views(people, reserved=()):
    views = {}
    for n, p in people.items():
        # 同一段行程结束后才产生的见闻和工时不能倒流到这次路遇中。
        recent = [m for m in p['memory'] if m['tag'] in public_topics]
        views[n] = {
            k: p[k] for k in ('wish', 'wish_progress', 'debt', 'energy', 'concern', 'grievance', 'priority')
        }
        views[n].update(
            trust=p['trust'].copy(),
            committed=bool(p['plan']) or n in reserved,
            topic=recent[-1] if recent else None,
        )
    return views


def _landmark(point, map_data):
    floor = point['floor']
    sites = map_data['floors'][floor - 1]['sites']
    near = min(sites, key=lambda s: abs(s['x'] - point['x']) + abs(s['y'] - point['y']))
    return near['name'] if (near['x'], near['y']) == (point['x'], point['y']) else f"{near['name']}附近"


def speak_on_walk(game, pair, views, moment, tick, point, map_data):
    first, second = pair
    people = game.people
    if people[first]['contacts'].get(second, -3) >= game.day - 1:
        return False
    # 谁先开口由他自己的愿望、怨气和这段关系决定。
    def motive(n, other):
        p = views[n]
        return (
            p['concern'] // 3 + p['grievance'] * 3 + p['trust'].get(other, 48) // 3 + game._roll(n, '想开口') // 3
        )

    if motive(second, first) > motive(first, second):
        first, second = second, first
    if views[second]['debt'] > views[first]['debt']:
        first, second = second, first
    a, b = views[first], views[second]
    due = game.day + int(game.hour >= 18)
    asks_relief = (
        a['debt'] > 0
        and due <= 10
        and not any(r['requester'] == first and r['due'] >= game.day for r in game.data['relief'])
    )
    if not asks_relief:
        if any(views[n]['committed'] or people[n]['plan'] for n in pair) or a['wish_progress'] > 0:
            return False
        last = people[first]['last_invited']
        if (last and game.day - last < 3) or game.day == 10:
            return False
    if game._roll(first + second, '擦肩') > 23 + (a['trust'].get(second, 48) - 45) // 2 + a['grievance']:
        return False
    floor_place = _landmark(point, map_data)
    paths = [people[n]['route'] for n in (first, second)]
    poses = [path[min(tick, len(path) - 1)] for path in paths]

    def say(n, other, text, tag):
        e = game._event(
            'talk',
            n,
            other,
            text,
            time=moment,
            place=floor_place,
            duringWalk=True,
            approach={
                who: [
                    people[who]['route'][min(i, len(people[who]['route']) - 1)]
                    for i in range(max(0, tick - 2), tick + 1)
                ]
                for who in (n, other)
            },
            positions=poses if n == first else list(reversed(poses)),
            point=point,
            tick=tick,
        )
        for who in (n, other):
            game._remember(who, tag, f'{floor_place}，{n}对{other}说：{text}', e['id'])
        return e

    for n, other in ((first, second), (second, first)):
        people[n]['contacts'][other] = game.day
    if asks_relief:
        place = ROSTER[first]['地点']
        ask = say(first, second, f"我还有{a['debt']}班轮休没拿。能替我问问，有没有人第{due}天晚班来{place}顶一班？", 'ask_relief')
        game.data['relief'].append(dict(requester=first, broker=second, due=due, status='asked', ask=ask['id']))
        return True
    topic = a['topic']
    recent = topic and game.day - topic['day'] < 3
    if recent and topic['tag'] in ('dry', 'overtime', 'broken', 'refusal'):
        key = 'copy'
        evidence = shorten(topic['text'], 60)
        request = f'这件事我一直记着：“{evidence}”。晚上能帮我在资料室把记录誊一份吗？'
    else:
        key = a['wish']
        lead = f"我刚看到一件事：“{shorten(topic['text'], 56)}”。" if recent and topic['tag'] == 'notice' else ''
        request = lead + '我' + WISHES[key][0] + '。晚上一起' + WISHES[key][3] + '，行吗？'
    people[first]['last_invited'] = game.day
    offer = say(first, second, request, 'invited')
    if recent and topic['tag'] == 'notice':
        offer['because'] = topic['source']
        game._remember(
            second,
            'notice_relay',
            f"{first}在{floor_place}转述过：“{shorten(topic['text'],56)}”。这是我听来的。",
            offer['id'],
        )
    burden = b['debt'] * 7 + b['grievance'] * 2 + max(0, 45 - b['energy'])
    trust = b['trust'].get(first, 48)
    if b['energy'] < 35 or burden > 28:
        say(second, first, f"我还有{b['debt']}班轮休没拿，今晚只想歇脚。" if b['debt'] else '这班走下来腿软，我先回去睡。', 'declined')
        return True
    if trust + (10 if key == b['wish'] else 0) < 40 + game._roll(second + first, '应约') // 3:
        say(second, first, '我想把手头的事情先收好。这回别等我了。', 'declined')
        return True
    due = game.day + int(game.hour >= 20)
    if due >= 10:
        say(second, first, '要收任期末班了。这事我自己记在簿上，下回再约。', 'declined')
        return True
    confirmation = say(second, first, f"好，第{due}天晚饭后我去{WISHES[key][1]}找你。", 'accepted')
    for name, other in ((first, second), (second, first)):
        people[name]['plan'] = {
            'other': other,
            'purpose': key,
            'due': due,
            'offer': offer['id'],
            'because': confirmation['id'],
        }
    return True


def keep_evening_plans(game, busy):
    handled = set()
    for n, p in game.people.items():
        plan = p['plan']
        if not plan or plan['due'] != game.day or n in handled:
            continue
        pair = n, plan['other']
        handled.update(pair)
        wish = WISHES[plan['purpose']]
        came = []
        for who in pair:
            person = game.people[who]
            person['plan'] = None
            if who in busy or person['shift'] in ON_DUTY or person['energy'] < 32:
                reason = '已有饭约' if who in busy else '还得值班' if person['shift'] in ON_DUTY else '实在走不动了'
                explanation = (
                    f'我已经在{wish[1]}，但{reason}，没能与你一起做约好的事。'
                    if person['place'] == wish[1]
                    else f'上次路上约的事我记着；我{reason}，这次赶不过去。'
                )
                game._letter(who, pair[1] if who == n else n, explanation, 'missed')
                continue
            came.append(who)
            game._move(who, wish[1], f'赴路上定下的约，到{wish[1]}等人')
            proof = game._action(who, f"按路上的约定到了{wish[1]}，等{plan['other'] if who == n else n}来碰面。", 'arrived')
            proof.update(socialAction='arrived', because=plan['because'])
        if len(came) == 2:
            proof = game._action(pair[0], f'{pair[1]}也到了，两人{wish[2]}。', 'reliable')
            proof['because'] = plan['because']
            game._remember(pair[1], 'reliable', proof['text'], proof['id'])
            if plan['purpose'] == 'bench':
                store_finished_lamp(game, pair, proof)
            for who, other in (pair, pair[::-1]):
                person = game.people[who]
                person['trust'][other] = min(100, person['trust'].get(other, 48) + 5)
                person['energy'] = min(98, person['energy'] + 2)
                if person['wish'] == plan['purpose']:
                    person['wish_progress'] += 1
                person['activity'] = wish[2]
        elif came:
            absent = pair[1] if came[0] == pair[0] else pair[0]
            if game.people[absent]['place'] == wish[1]:
                detail = f'我也在{wish[1]}，但这次没有一起做约好的事。'
            else:
                detail = f'这次没有在约好的地方等到{absent}。'
            game._action(came[0], detail, 'waited')


def pass_relief_letters(game):
    """三角通信。转问者只能依据自己的通讯录寻找肯接原岗的人。"""
    for request in game.data['relief']:
        if request['status'] != 'asked':
            continue
        requester, broker = request['requester'], request['broker']
        p = game.people[broker]
        contacts = set(p['trust']) | set(p['contacts'])
        candidates = sorted(
            n
            for n in contacts
            if n in game.people and n not in (requester, broker) and ROSTER[n]['部门'] == ROSTER[requester]['部门']
        )
        if not candidates or request['due'] < game.day:
            request['status'] = 'unanswered'
            game._letter(broker, requester, '我认识的人里没有能接你本岗的，这班还得另找。', 'no_cover')
            continue
        known_work = {}
        for n in candidates:
            experience = dealing(p, n)
            if experience and experience[0] == 'kept' and trust_custody(p, n):
                known_work[n] = experience[2]
        helper = max(candidates, key=lambda n: (n in known_work, p['trust'].get(n, 48)))
        request['helper'] = helper
        due = request['due']
        place = ROSTER[requester]['地点']
        # 有人抄下交班细节，有人只记住大意；收件人可向本人复核。
        vague = '书面' not in p['priority'] and game._roll(broker, '漏记时间') < 44
        timing = '好像是下一个晚班，我没抄日期' if vague else f'第{due}天晚班'
        reason = f"上回我同你办过的事落了实，这回先来问你。" if helper in known_work else ''
        relay = game._letter(broker, helper, f'{requester}在路上托我转问。{reason}{timing}，你能替一班{place}吗？', 'relay')
        relay['because'] = request['ask']
        if helper in known_work:
            relay['selectionSource'] = known_work[helper]['source']
        h = game.people[helper]
        trusted = h['trust'].get(broker, 48)
        if vague:
            if '核对' in h['priority'] or trusted >= 60:
                game._letter(helper, requester, '转来的信少了日期。我愿意考虑，先请你确认是哪一班。', 'check')
                game._letter(requester, helper, f'是第{due}天18时在{place}，只替一班。', 'verified')
            else:
                game._letter(helper, broker, '日期没写，我怕两个班撞上。这次我不签。', 'declined')
                request['status'] = 'unclear'
                continue
        if h['energy'] < 48 or h['debt'] or trusted < 42 or h['grievance'] >= 4:
            game._letter(helper, requester, '这次没法替，我的工时和休息还排不开。', 'declined')
            request['status'] = 'declined'
            continue
        ack = game._letter(helper, requester, f'我签了第{due}天晚班的代班意向。到{place}当面交簿才算数。', 'volunteer')
        ack['because'] = relay['id']
        request.update(status='signed', reply=ack['id'])


def settle_relief(game):
    for request in game.data['relief']:
        if request['status'] != 'signed' or request['due'] != game.day:
            continue
        n, helper = request['requester'], request['helper']
        p, h = game.people[n], game.people[helper]
        reason = ''
        if p['shift'] == '补休' or not p['debt']:
            reason = '轮休簿上已还过这班'
        elif (
            p['assignment'] == 'extend'
            and n in game.data['site_crew']
            and request.get('decision') != 'approved'
        ):
            reason = '借调台仍扣着你的原班，替岗簿办不下来'
        elif h['shift'] or h['assignment'] or h['debt'] or h['energy'] < 40:
            reason = '我的新班和代班撞了'
        elif helper in ('苏牧', '许澄') and game.data['support'] == 'water' and not game.data['support_used']:
            reason = '刚来的市政支援单把我调走了'
        elif game.data['resolution'] and helper in game.data['resolution']['roster'].values():
            reason = '我接了联席班的钥匙'
        if reason:
            ack = game.data['log'][int(request['reply'][1:]) - 1]
            msg = game._letter(helper, n, f"我在第{ack['day']}天{ack['time']}答应的替班没落地：{reason}。", 'failed_cover')
            msg['because'] = request['reply']
            request['status'] = 'failed'
            continue
        proof = game._cover(n, helper)
        proof.update(socialAction='covered', because=request['reply'], forResident=n)
        game._letter(helper, '市长', f'在{ROSTER[n]["地点"]}我已替{n}签收晚班，今天的轮休可以从欠账中勾掉。', 'cover_report').update(tag='cover_report', because=proof['id'])
        request['status'] = 'done'


def annotate_memory(note, event, resident):
    kind = event['kind']
    if kind == 'letter':
        if event['from'] == resident:
            basis = '本人去信'
        elif event['from'] == '市长':
            basis = '市长来信'
        else:
            basis = '居民来信'
    elif kind == 'action':
        basis = '亲历'
    elif kind == 'talk':
        basis = '当面听到'
    else:
        basis = '公开原文'
    if note['tag'] in ('accepted', 'sent:volunteer', 'meal', 'invited', 'volunteer', 'trial', 'entrusted'):
        basis = '约定或意向'
    note.update(
        basis=basis,
        place=event.get('place', ''),
        participants=[n for n in (event['from'], event['to']) if n in ROSTER],
    )


# 同一件事的邀约与结果使用不同标签，但它们可以由相同的日常说法问起。
MEAL_RECORDS = {'meal', 'sent:meal', 'supper', 'missed_visit', 'waited_exchange', 'exchange'}
TRANSFER_RECORDS = {
    'exchange',
    'missed_visit',
    'waited_exchange',
    'entrusted',
    'missed_copy',
    'original',
    'received_key',
    'cover',
}
SHIFT_RECORDS = {
    'worked',
    'refusal',
    'overtime',
    'cover',
    'paid',
    'received_key',
    'volunteer',
    'sent:volunteer',
}


def requested_day(question, day):
    explicit = re.search(r'第(\d{1,2})天', question)
    if explicit:
        return int(explicit[1])
    if '前天' in question:
        return day - 2
    if re.search(r'昨[天晚早日]', question):
        return day - 1
    if re.search(r'今[天早晚日]', question):
        return day
    return None


def question_event_groups(question):
    groups = []
    if re.search(r'晚饭|饭后|饭约|食堂|吃饭|饭桌', question):
        groups.append(MEAL_RECORDS)
    if re.search(r'交给|转交|递给|拿过|收下|交接物|接了什么|给你什么|给你东西', question):
        groups.append(TRANSFER_RECORDS)
    if re.search(r'签到|点名|替岗|领钥匙|到岗|检修台', question):
        groups.append(SHIFT_RECORDS)
    return groups


def witnessed_answer(name, person, question, day):
    """检索事实、地点与当事人。市长的提问可以指向证据，本身不能担保事情发生。"""
    if not re.search(
        r'昨天|昨晚|前天|那天|那次|上次|刚才|是否|亲自|亲眼|实际|亲历|记得|记不记得|见过|见到|去过|真的|真是|发生过|拿到|到过|到场|收到过|见面|拿过|收过|交给|没见到|留着了',
        question,
    ):
        return None
    due = requested_day(question, day)
    groups = question_event_groups(question)
    names = [n for n in ROSTER if n != name and n in question]
    stem = question
    for n in (name, *names):
        stem = stem.replace(n, ' ')
    stem = re.sub(r'昨天|昨晚|那天|实际|你记得|你|今天|听说|了吗|昨天|市长|亲自|是不是|真是|告诉|给你的|为什么', ' ', stem)
    query = terms(stem)
    # 问到具体物品时，另外一顿饭、另一张纸的同地事实不可拿来作答。
    objects = [
        term
        for term in (
            '豆荚',
            '交接簿',
            '工单纸',
            '手灯',
            '种名',
            '灯线',
            '扳手',
            '豆汤',
            '干种子',
            '灯罩',
            '滤网',
            '钥匙',
            '压力表',
            '副本',
            '原单',
        )
        if term in question
    ]
    actual = []
    reported = []
    for m in person['memory']:
        if m.get('basis') in ('市长来信', '本人去信') or (due is not None and due != m['day']):
            continue
        if objects and not any(term in m['text'] for term in objects):
            continue
        if names and not all(n in m['participants'] or n in m['text'] for n in names):
            continue
        score = len(query & terms(m['text'] + m.get('place', '')))
        semantic = sum(m['tag'] in g for g in groups)
        score += semantic * 4
        if objects:
            score += 3
        if score < (1 if names else 2):
            continue
        (actual if m['basis'] == '亲历' else reported).append((score, m))
    if actual:
        m = max(reversed(actual), key=lambda x: x[0])[1]
        return f"第{m['day']}天，我自己的现场记录是：{m['text']}", m['source']
    if reported:
        m = max(reversed(reported), key=lambda x: x[0])[1]
        return f"我的记录只到{m['basis']}这一步：{shorten(m['text'],110)}。我没有亲历记录能确认后来发生了什么。", m['source']
    return '我没有亲历记录可以确认这件事。你在信里提到了，我这边没有可核对的经过。', None


def received_letter(name, person, question, day, exclude=None):
    senders = [n for n in (*ROSTER, '市长') if n != name and n in question]
    if not senders or not re.search(r'收[过到]|来信|寄给|写给|写的|发.*信', question):
        return None
    due = requested_day(question, day)
    topics = (
        (r'饭|赴宴|豆荚|食堂', ('饭', '食堂', '豆荚')),
        (r'替班|代班|顶班', ('替', '代班', '顶一班')),
        (r'副本|原单', ('副本', '原单')),
        (r'灌溉|水渠|水表', ('灌溉', '水渠', '水表', '水位')),
        (r'轮休|补休', ('轮休', '补休', '欠休')),
    )
    cues = [keys for match, keys in topics if re.search(match, question)]
    matches = []
    for m in person['memory']:
        if (exclude and m['source'] == exclude) or (due is not None and m['day'] != due):
            continue
        sender = next((n for n in senders if m['text'].startswith(n + '写来：')), None)
        if not sender:
            continue
        body = m['text'].split('写来：', 1)[1]
        if cues and not any(word in body for keys in cues for word in keys):
            continue
        matches.append((sender, m, body))
    if not matches:
        return f"我自己的收件记录里没有找到{'、'.join(senders)}写的这封信。我不知道原话。", None
    if len(matches) > 1:
        return f"我这儿有{len(matches)}封符合你所说的来信。你问的是哪一天、哪件事？", None
    sender, m, body = matches[0]
    return f"第{m['day']}天，{sender}写给我（{name}）：“{shorten(body,220)}”", m['source']


def shift_answer(person, question, day, hour):
    if not re.search(r'如果.*(?:补休|轮休|替班)|谁.*(?:接.*班|替.*班|替岗)|(?:补休|替班).*(?:代价|影响|少|减产)|批准.*(?:代班|放班)', question):
        return None
    when = requested_day(question, day)
    notes = [m for m in person['memory'] if m['day'] == (day if when is None else when)]
    if not re.search(r'如果|假如|假设', question):
        facts = [m for m in notes if m['tag'] in ('paid', 'cover', 'sent:failed_cover', 'failed_cover')]
        if facts:
            m = facts[-1]
            return f"第{m['day']}天的交班记录：{m['text']}", m['source']
    requests = [m for m in notes if m['tag'] == 'sent:proposal']
    if requests:
        proposal = requests[-1]
        intent = next(
            (
                m
                for m in reversed(notes)
                if m['tag'] == 'volunteer' and m['text'].split('写来：')[0] in proposal['text']
            ),
            None,
        )
        if intent:
            helper = intent['text'].split('写来：')[0]
            result = f"{helper}已经回签第{proposal['day']}天18时的替班意向。我的申请写明，放这一班会让检修台少一人，预装备件可能减产。"
            if hour < 18 and proposal['day'] == day:
                result += '18时要等本人到岗才销账。'
            return result, proposal['source']
    return '我自己的记录里没有对应的替班回签和交班实录，不能说谁会到岗。', None


# Only the participant's own observation or a letter delivered directly to them can
# change their judgment. A promise, a mayor's assertion, and a third-party report cannot.
OUTCOMES = {
    'exchange': ('kept', '物件'), 'kept_word': ('kept', '单据'), 'reliable': ('kept', '共事'),
    'paid': ('kept', '替班'), 'waited_exchange': ('missed', '物件'), 'missed_copy': ('missed', '单据'),
    'waited': ('missed', '共事'), 'meal_decline': ('warned', '赴约'), 'failed_cover': ('blocked', '替班'),
}


def dealing(person, other, day=None):
    for note in reversed(person['memory']):
        result = OUTCOMES.get(note['tag'])
        if not result or (day is not None and note['day'] != day):
            continue
        if other not in note.get('participants', ()) and other not in note['text']:
            continue
        if note['tag'] == 'paid' and other+'实际替岗' not in note['text']:
            continue
        if note['tag'] in ('meal_decline', 'failed_cover'):
            if not note['text'].startswith(other + '写来：'):
                continue
        elif note.get('basis') not in ('亲历', '当面听到'):
            continue
        return (*result, note)
    return None


def relationship_answer(name, person, text, day):
    direct = re.search(r'守信|信得过|能不能信|靠不靠谱|靠得住|打交道|托付|原单.*给',text)
    future = re.search(r'还(?:会|敢)|下次|以后|愿(?:不愿)?意|敢不敢|放心|会不会',text)
    task = re.search(r'托给|交给|托人|委托|借给|借出|托.*保管|交接|替班|代班|顶班|替.*班',text)
    if not direct and not (future and task):
        return None
    names = [n for n in ROSTER if n != name and n in text]
    if len(names) != 1:
        return '你问的是哪位同事？我得照自己同那个人办过的事来说。', None
    other = names[0]
    experience = dealing(person,other,requested_day(text,day))
    if not experience:
        return f'我没有和{other}办过这类事的亲历或本人回信，还说不准。', None
    outcome, domain, note = experience
    citation = f"第{note['day']}天{note.get('time', '')}，{note['text']}"
    wanted = '工具' if re.search(r'借给|借出|扳手|工具',text) else '替班' if re.search(r'替班|代班|顶班|替.*班',text) else '交接'
    if outcome == 'kept':
        if trust_custody(person, other):
            decision = f'下回有{wanted}的事，我愿意再托{other}，到场再交接。'
        else:
            decision = f'下回有{wanted}的事，我愿意先同{other}试一次小件。'
        if domain == '物件':
            lead = '这回是我亲手经办的。'
        else:
            lead = ''
    elif outcome == 'warned':
        lead = '对方提前回了信，我没把这一回算作失约。'
        decision = f'下回要托{other}，我会先问哪班有空。'
    elif outcome == 'blocked':
        lead = '这是对方回信说的经过。'
        decision = f'下次我会先同{other}核对班表，再定人。'
    else:
        lead = '我只知道那回没碰上。'
        decision = f'要再托{other}办{wanted}，我会先要一个能到的时刻。'
    if wanted == '工具' and domain != '工具':
        decision += '这条经历里没有工具借还的交接。'
    return f'{citation} {lead}{decision}', note['source']


def personal_answer(name, p, text, day, hour, question_source=None):
    """定点事实问题使用写信者自己的记录。返回可点击回查的世界事件ID。"""
    mail = received_letter(name, p, text, day, question_source)
    if mail is not None:
        return mail
    relationship = relationship_answer(name, p, text, day)
    if relationship is not None:
        return relationship
    shift = shift_answer(p, text, day, hour)
    if shift is not None:
        return shift
    history = p['diary']
    if re.search(r'爽约|失约|没(?:去|来|赴约)|没能赴约|没赶上|放鸽子', text):
        due = day - 1 if '昨天' in text else None
        notes = [m for m in history if due is None or m['day'] == due]
        sent = [
            m
            for m in notes
            if m['tag'] in ('sent:missed', 'sent:failed_cover') and any(w in m['text'] for w in ('赶不过去', '没落地'))
        ]
        if sent:
            m = sent[-1]
            return f"第{m['day']}天，{m['text']}。".replace('。。', '。'), m['source']
        waited = [m for m in notes if m['tag'] == 'waited']
        if waited:
            m = waited[-1]
            return f"按我的当晚记录，我到了：{m['text']}", m['source']
        return '我没有记下那次爽约的经过，没法跟你说原因。', None
    if re.search(r'打算|接下来|下一步|有什么约|有什么安排|和谁有约|想做什么|最想|最在意|心愿', text):
        plan = p['plan']
        if plan:
            purpose, dest, _, _ = WISHES[plan['purpose']]
            intro = f"我{purpose}，" if plan['purpose'] == p['wish'] else ''
            return f"{intro}已和{plan['other']}约好第{plan['due']}天20时在{dest}碰面。", plan['because']
        signed = [m for m in p['memory'] if m['tag'] == 'sent:volunteer' and f'第{day}天晚班' in m['text']]
        if signed and hour < 18:
            m = signed[-1]
            return m['text'], m['source']
        if p['shift'] in ON_DUTY and hour >= 18:
            notes = [
                m for m in history if m['day'] == day and m['tag'] in ('cover', 'received_key', 'overtime')
            ]
            m = notes[-1] if notes else None
            return f"我还要在{p['place']}值这班。我{WISHES[p['wish']][0]}，得等下班。", m['source'] if m else None
        nextwish = '已经和人做过一回了，还没另约下一次。' if p['wish_progress'] else '还没跟人定下时间。'
        return f"我是{ROSTER[name]['岗位']}。我{WISHES[p['wish']][0]}，{nextwish}", None
    if re.search(r'谁替|谁帮|哪位.*替|上次.*补休|上次.*代班|最近.*帮', text):
        relevant = [m for m in history if m['tag'] in ('cover', 'paid')]
        if relevant:
            m = relevant[-1]
            return f"第{m['day']}天交班时，我记下了这条：{m['text']}", m['source']
        return '我的交班记录里还没有实际替过这班的人。', None
    return None


def trust_custody(person, courier):
    """工作侧重与担忧决定托付原始单据所需的信任；履约经验通过同一份关系记录生效。"""
    threshold = 48 + person['concern'] // 12
    if '书面' in person['priority']:
        threshold += 4
    elif '核对' in person['priority']:
        threshold += 2
    elif '轮休' in person['priority']:
        threshold -= 3
    return person['trust'].get(courier, 48) >= threshold


def water_receipt(game, witnesses, reading):
    active = game.data['custody']
    if active is None:
        # 正常读数由当班人自己报告；只在红线或观察员在场的数据交接班才讨论原件去向。
        if len(witnesses) < 3 and game.data['water'] > 2:
            return
        keeper, courier = sorted(witnesses, key=lambda n: game._roll(n, '轮抄'))[:2]
        k = game.people[keeper]
        src = game._recent(keeper, 'dry' if game.data['water'] <= 2 else 'water', 1)[-1]['source']
        active = {'keeper': keeper, 'courier': courier, 'day': game.day, 'reading': reading, 'source': src}
        game.data['custody'] = active
        if not trust_custody(k, courier):
            response = game._talk(keeper, courier, '这张原单我先留着。你抄一张，明天下午拿回渠口给我对两栏，我再托你送原件。', 'trial')
            proof = game._action(courier, '当面抄下水量和进水数，答应明天带副本来校。', 'copied')
            active.update(status='trial', due=game.day + 1, promise=proof['id'], refusal=response['id'])
            return
    elif active['status'] != 'trial' or game.day < active['due']:
        return

    keeper, courier = active['keeper'], active['courier']
    p = game.people[keeper]
    if active.get('status') == 'trial':
        if keeper not in witnesses or courier not in witnesses:
            active['status'] = 'missed'
            if keeper in witnesses:
                game._action(keeper, f'等到巡水结束也没见{courier}带副本来，原单仍在自己手里。', 'missed_copy')
            if courier in witnesses:
                game._action(courier, f'带副本回渠口，{keeper}不在场，没能当面核对。', 'missed_copy')
            return
        proof = game._talk(courier, keeper, f'昨天说好拿回来的副本在这儿。请照你的原件核：{active["reading"]}', 'copy_returned')
        game._remember(keeper, 'kept_word', f'{courier}依约带回副本，我亲自对过两栏。', proof['id'])
        p['trust'][courier] = min(100, p['trust'].get(courier, 48) + 9)
        active['proof'] = proof['id']
        if not trust_custody(p, courier):
            active['status'] = 'retained'
            game._action(keeper, '在副本上勾过两栏，原件仍锁回自己的柜子。', 'retained')
            return
    reason = '昨天那份副本你亲手拿回来了。' if 'proof' in active else '这班我信得过你。'
    e = game._talk(keeper, courier, reason + '把这张巡水原单交给市长，回信时说一声。', 'entrusted')
    e.update(socialAction='entrusted', because=active.get('proof', active['source']))
    active.update(status='entrusted', delegate=e['id'])


def post_water_receipt(game):
    record = game.data['custody']
    if record and record['status'] == 'entrusted':
        n = record['courier']
        e = game._letter(
            n, '市长', f"受{record['keeper']}所托，交第{record['day']}天的巡水原单：{record['reading']}", 'original'
        )
        e.update(socialAction='original_delivered', because=record['delegate'])
        game._letter(n, record['keeper'], '原单已送到市长的收件筐，你可以在存根上打勾了。', 'receipt')
        record.update(status='delivered', delivered=e['id'])


def suggest_release(game):
    """已经互通信、确实有替岗意向，但当班工人尚未获准离开加班台。"""
    if not 9 <= game.hour < 18 or any(r.get('proposal') and r['due'] == game.day for r in game.data['relief']):
        return
    for r in game.data['relief']:
        if r['status'] != 'signed' or r['due'] != game.day:
            continue
        n, helper = r['requester'], r['helper']
        p, h = game.people[n], game.people[helper]
        if (
            not p['debt']
            or p['assignment'] != 'extend'
            or n not in game.data['site_crew']
            or h['debt']
            or h['energy'] < 40
            or h['assignment']
            or h['shift']
        ):
            continue
        if (
            helper in ('许澄', '苏牧')
            and game.data['support'] in ('rest', 'water')
            and not game.data['support_used']
        ):
            continue
        text = f"我的轮休簿还欠{p['debt']}班，今天检修又点到了我。{helper}已回信，愿意18时替我接{ROSTER[n]['地点']}。请只放我这班补休：检修台今晚会少一人，预装备件可能减产。18时交班前需要您签字。"
        e = game._letter(n, '市长', text, 'proposal')
        e['because'] = r['reply']
        r.update(proposal=e['id'], decision='pending', proposal_text=text)
        return


def proposal_rows(game):
    rows = []
    for r in game.data['relief']:
        if not r.get('proposal'):
            continue
        status = r['decision']
        if r['due'] < game.day or game.hour >= 18:
            status = (
                'completed'
                if r['status'] == 'done'
                else 'failed'
                if status == 'approved'
                else 'expired'
                if status in ('pending', 'deferred')
                else status
            )
        live = (
            r['due'] == game.day
            and game.hour < 18
            and not game.data['outcome']
            and (status == 'pending' or (status == 'deferred' and game.hour >= 16))
        )
        water = r.get('kind') == 'filter'
        actions = [
            ('approved', f"批准{r['helper']}短班清滤" if water else f"批准{r['requester']}补休"),
            ('declined', '不批这次短班' if water else '不批准这次替班'),
        ]
        if game.hour < 16 and status == 'pending':
            actions.append(('deferred', '16时再议'))
        choices = (
            [
                dict(id=f"proposal/{r['proposal']}/{decision}", decision=decision, label=label)
                for decision, label in actions
            ]
            if live
            else []
        )
        rows.append(
            dict(
                kind=r.get('kind', 'relief'),
                id=r['proposal'],
                source=r['proposal'],
                day=r['due'],
                deadline='18:00',
                helper=r['helper'],
                status=status,
                text=r['proposal_text'],
                choices=choices,
                **{'from': r['requester']},
            )
        )
    return rows


def decide_proposal(game, key):
    _, source, decision = key.split('/')
    r = next(r for r in game.data['relief'] if r.get('proposal') == source)
    n, h = r['requester'], r['helper']
    r['decision'] = decision
    if r.get('kind') == 'filter':
        answer = {
            'approved': f'批准{h}18时做一小时清滤，凭现场交单与水表核算。',
            'deferred': '16时再议，先不要离开原岗。',
            'declined': '本班留人收尾，不签清滤单。',
        }[decision]
        e = game._letter('市长', n, answer, 'decision')
        e['because'] = source
        if decision == 'approved':
            game._letter(n, h, '市长回签了。18时在中层水渠接我的单，我在那里复测。', 'rendezvous')['because'] = e['id']
        return
    if decision == 'approved':
        answer = f'批准你本班18时交出借调工位，等{h}实际到场后办理一班补休。'
    elif decision == 'deferred':
        answer = '现在暂缓，16时再答复；两人先照原工单做事。'
    else:
        answer = '本次保留检修工位。今晚照原借调单，不批准这次单独放班。'
    e = game._letter('市长', n, answer, 'decision')
    e['because'] = source
    if decision == 'approved':
        confirm = game._letter(n, h, f'市长回签了。我现在确认约你18时到{ROSTER[n]["地点"]}交值班簿，见面才销账。', 'rendezvous')
        confirm['because'] = e['id']


def revisit_dinner(game):
    """失约后的留物者只知道自己在桌边的经历和收到的回信。"""
    old = game.data['dinner']
    if not old or old['state'] not in ('missed', 'declined') or old['day'] >= game.day or game.day >= 10:
        return
    host, original = old['host'], old['original']
    h = game.people[host]
    if old.get('last_try', 0) == game.day:
        return
    old['last_try'] = game.day
    if h['energy'] < 48 or h['plan'] or not old.get('retained'):
        return
    # 第一次优先约原来的饭伴。收到对方婉拒以后才可能另外约一个可信的熟人。
    guest = original
    if old['state'] == 'declined':
        if game.day - old['day'] < 2:
            return
        close = [
            n for n in set(h['trust']) | set(h['contacts']) if n in game.people and n not in (host, original)
        ]
        if not close:
            return
        guest = max(sorted(close), key=lambda n: (h['trust'].get(n, 48), game._roll(host + n, '饭伴')))
        # 留给原来饭伴的东西仍属原约，不会私下转送给新人。
    item = old['item']
    why = old.get('reason', old['retained'])
    text = f'上次桌边没等到你，{item}还在我这儿。今晚20时在中层食堂见，能来吗？' if guest == original else f'原来同桌的人婉拒了。今晚20时你愿意到中层食堂同我吃饭吗？'
    invite = game._letter(host, guest, text, 'meal')
    invite['because'] = why
    g = game.people[guest]
    if g['assignment'] == 'extend' and guest in game.data['site_crew']:
        answer = '我刚在检修台点过名，晚班还要留台，这一回别给我留座了。'
    elif g['plan'] or g['energy'] < 36 or g['debt'] >= 2:
        answer = '我得先顾已经排好的事，这一回别给我留座了。'
    elif g['trust'].get(host, 48) + game._roll(host + guest, '改约意愿') // 5 < 48:
        answer = '这回我想自己吃，改天碰上再说。'
    else:
        answer = '我看过自己的白班单，今晚有空。20时到中层食堂碰面。'
    agreed = '有空' in answer
    reply = game._letter(guest, host, answer, 'meal_accept' if agreed else 'meal_decline')
    reply['because'] = invite['id']
    game.data['dinner'] = dict(
        host=host,
        guest=guest,
        original=original,
        day=game.day,
        item=item,
        state='accepted' if agreed else 'declined',
        invite=invite['id'],
        because=why,
        reason=reply['id'],
        retained=old['retained'],
        last_try=game.day,
    )


def request_filter_shift(game, witnesses):
    d = game.data
    if d['water'] > 2 or (d['damage'] and d['damage']['active']):
        return
    for n in witnesses:
        measurement = next(
            m for m in reversed(game.people[n]['memory']) if m['tag'] == 'dry' and m['day'] == game.day
        )
        game._remember(n, 'filter_witness', f"我在渠边亲自读到{d['water']}格。", measurement['source'])
    readings = [
        n
        for n in witnesses
        if any(m['tag'] == 'filter_witness' and m['day'] == game.day - 1 for m in game.people[n]['memory'])
    ]
    recent = [r for r in d['relief'] if r.get('kind') == 'filter' and game.day - r['due'] <= 2]
    if recent:
        last = recent[-1]
        if d['water'] <= 1 and game.day > last['due'] and last['status'] != 'done':
            present = next((n for n in readings if n == last['requester']), None)
            if present:
                post = game._post(present, f"我先前提交的一人清滤尚未办成，今天复测只有{d['water']}格。请两层带当班签收页来核。", 'water_case')
            else:
                return
            text = f"第{last['due']}天提出的一人清滤未成行。今日渠边复测只剩{d['water']}格，请两层凭签收页议班。"
            for n in readings:
                if n != present:
                    e = game._talk(present, n, text, 'water_warning')
                    source = e['id']
                else:
                    source = post['id']
                detail = '我拿自己先前签的单对过。' if n == present else f'我与{present}当面核过先前的单。'
                game._remember(n, 'unresolved_water', f"在渠边复测{d['water']}格。" + detail, source)
            recipient = '陈冬'
            warning = game._letter(present, recipient, text, 'unresolved_water')
            # 签字原测记录只有本来做书面交接的人会附上，其他人只送一次口述的申诉。
            if '书面' in game.people[present]['priority']:
                note = next(m for m in reversed(game.people[present]['memory']) if m['tag'] == 'filter_witness')
                game._letter(
                    present,
                    recipient,
                    f"随信附签名原始读数，{note['text']}记录号{note['source']}；申请回签号{last['reply']}。",
                    'attached_reading',
                )['because'] = note['source']
            warning['because'] = post['id']
        if game.day - recent[-1]['due'] < 2:
            return
    if not readings or d['support'] == 'water':
        return
    # 源于本人的通讯与关系。先征询再答应；执行时仍要复核正式排班与体力。
    for n in sorted(readings, key=lambda x: game._roll(x, '清滤提议')):
        p = game.people[n]
        roster = sorted(
            (
                k
                for k in set(p['trust']) | set(p['contacts'])
                if k in game.people
                and k not in witnesses
                and ROSTER[k]['岗位'] not in ('农场替班员',)
                and ROSTER[k]['部门'] == '农场'
            ),
            key=lambda k: (-p['trust'].get(k, 48), game._roll(k, '清滤帮手')),
        )
        if not roster:
            continue
        h = roster[0]
        ask = game._letter(n, h, '我的巡水簿连续两天压红线。愿不愿18时放下自己的收尾活，来渠口跟我对单、临时清一道滤网？', 'filter_ask')
        worker = game.people[h]
        if worker['debt'] or worker['assignment'] or worker['energy'] < 45 or worker['plan']:
            game._letter(h, n, '我的班或私人约定已经排满，今晚不能签这一小时。', 'declined')
            return
        ack = game._letter(h, n, f'我可以在18时到渠口跟你交单，清一道滤网。要占用我本岗的一小时，等市长签字。', 'filter_signed')
        ack['because'] = ask['id']
        text = f'我在渠边连续两次亲自读到红线。{h}回签愿意18时少做一小时本岗收尾，接我手上的单，清一道滤网，预计补一格水；两名正式替班员仍可另用。'
        proposal = game._letter(n, '市长', text, 'proposal')
        proposal['because'] = ack['id']
        d['relief'].append(
            dict(
                kind='filter',
                requester=n,
                helper=h,
                due=game.day,
                status='offered',
                reply=ack['id'],
                proposal=proposal['id'],
                decision='pending',
                proposal_text=text,
            )
        )
        return


def finish_filter_shift(game):
    for r in game.data['relief']:
        if not (r.get('kind') == 'filter' and r['due'] == game.day and r['decision'] == 'approved'):
            continue
        n, h = r['requester'], r['helper']
        occupied = any(game.people[x]['shift'] or game.people[x]['assignment'] == 'extend' for x in (n, h))
        nominated = game.data['resolution'] and ({n, h} & set(game.data['resolution']['roster'].values()))
        formal = game.data['support'] == 'water' and not game.data['support_used']
        if formal or occupied or nominated or game.people[h]['energy'] < 40:
            reason = '同一道滤网刚发给市政清渠班，我保留原岗。' if formal else '清滤没交成单，有人另在值班或体力不足。'
            game._letter(h, '市长', reason + '本次短班没有另外补水。', 'filter_failed')['because'] = r['proposal']
            r['status'] = 'failed'
            continue
        for who in (n, h):
            game._move(who, '中层水渠', '到渠边核对巡水单')
        hand = game._talk(n, h, '把巡水单交给你，按标线疏一道滤网，我在这边看水表。', 'filter_handover')
        hand['because'] = r['proposal']
        game.people[h].update(shift='清渠', activity='清通一道滤网，补做本岗收尾的工时已扣')
        game.people[n]['shift'] = '复测'
        game.people[h]['energy'] -= 8
        before = game.data['water']
        game.data['water'] = min(6, before + 1)
        proof = game._action(h, f"完成一小时清滤，蓄水从{before}格升到{game.data['water']}格。本岗收尾少做一小时。", 'filter_done')
        proof.update(because=hand['id'], socialAction='filtered')
        r.update(status='done', proof=proof['id'])
        game._letter(n, '市长', proof['text'], 'filter_receipt').update(because=proof['id'], meter=game.data['water'])
