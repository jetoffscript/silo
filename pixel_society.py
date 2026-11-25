"""居民在路上用自己的见闻相约，约定到点后才能成为履职记录。"""
from memory import shorten
from world import ROSTER


# 生活愿望依据已有工作侧重，不同部门的人也会有共同爱好。
WISHES = {
    'copy': ('想给交接簿留一份自己的抄本', '上层资料室', '把散页抄成两份，一人留一本', '去资料室抄一份交接簿'),
    'meal': ('希望晚班后能同人吃一顿热饭', '中层食堂', '盛了两碗热汤，一起坐下来吃饭', '到食堂煮一锅热汤'),
    'bench': ('想自己会修一盏下班路上用的灯', '下层工具间', '拆灯罩、换灯芯，试亮了手灯', '去工具间把旧手灯修好'),
}
ON_DUTY = ('领钥匙', '加班', '替岗', '清渠')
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
    if 'grievance' not in p:
        p['grievance'] = 0
        for m in p['memory']:
            remember_feeling(p, m['tag'])


def remember_feeling(person, tag):
    delta = GRIEVANCES.get(tag)
    if delta:
        person['grievance'] = min(12, max(0, person['grievance'] + delta))


def departure_views(people):
    views = {}
    for n, p in people.items():
        # 同一段行程结束后才产生的见闻和工时不能倒流到这次路遇中。
        recent = [m for m in p['memory'] if m['tag'] in public_topics]
        views[n] = {
            k: p[k] for k in ('wish', 'wish_progress', 'debt', 'energy', 'concern', 'grievance', 'priority')
        }
        views[n].update(trust=p['trust'].copy(), topic=recent[-1] if recent else None)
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
        if any(people[n]['plan'] for n in pair) or a['wish_progress'] > 0:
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
                game._letter(who, pair[1] if who == n else n, f'上次路上约的事我记着；我{reason}，这次赶不过去。', 'missed')
                continue
            came.append(who)
            game._move(who, wish[1], f'赴路上定下的约，到{wish[1]}等人')
            proof = game._action(who, f"按路上的约定到了{wish[1]}，等{plan['other'] if who == n else n}一起开工。", 'arrived')
            proof.update(socialAction='arrived', because=plan['because'])
        if len(came) == 2:
            proof = game._action(pair[0], f'{pair[1]}也到了，两人{wish[2]}。', 'reliable')
            game._remember(pair[1], 'reliable', proof['text'], proof['id'])
            for who, other in (pair, pair[::-1]):
                person = game.people[who]
                person['trust'][other] = min(100, person['trust'].get(other, 48) + 5)
                person['energy'] = min(98, person['energy'] + 2)
                if person['wish'] == plan['purpose']:
                    person['wish_progress'] += 1
                person['activity'] = wish[2]
        elif came:
            game._action(came[0], f"等到饭凉，{plan['other'] if came[0]==n else n}没来。把东西收好准备下次再约。", 'waited')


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
        helper = max(candidates, key=lambda n: p['trust'].get(n, 48))
        request['helper'] = helper
        due = request['due']
        place = ROSTER[requester]['地点']
        # 有人抄下交班细节，有人只记住大意；收件人可向本人复核。
        vague = '书面' not in p['priority'] and game._roll(broker, '漏记时间') < 44
        timing = '好像是下一个晚班，我没抄日期' if vague else f'第{due}天晚班'
        relay = game._letter(broker, helper, f'{requester}在路上托我转问。{timing}，你能替一班{place}吗？', 'relay')
        relay['because'] = request['ask']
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
        elif p['assignment'] == 'extend' and n in game.data['site_crew']:
            reason = '借调台仍扣着你的原班，替岗簿办不下来'
        elif h['shift'] or h['assignment'] or h['debt'] or h['energy'] < 40:
            reason = '我的新班和代班撞了'
        elif helper in ('苏牧', '许澄') and game.data['support'] in ('water', 'rest'):
            reason = '刚来的市政支援单把我调走了'
        elif game.data['resolution'] and helper in game.data['resolution']['roster'].values():
            reason = '我接了联席班的钥匙'
        if reason:
            msg = game._letter(helper, n, f'昨晚答应的替班没落地：{reason}。', 'failed_cover')
            msg['because'] = request['reply']
            request['status'] = 'failed'
            continue
        proof = game._cover(n, helper)
        proof.update(socialAction='covered', because=request['reply'], forResident=n)
        game._letter(helper, '市长', f'在{ROSTER[n]["地点"]}我已替{n}签收晚班，今天的轮休可以从欠账中勾掉。', 'cover_report')
        request['status'] = 'done'
