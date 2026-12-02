"""A pocket keepsake can be shown locally; only its witness can offer a signed description."""
from bunker.pixel.outside import stated_interest
from bunker.pixel.society import ON_DUTY
from bunker.pixel.space import route_beside
from bunker.simulation.world import ROSTER


# Inscriptions describe what the witness can see. Family traditions have a separate source.
ITEMS = {
    'ticket': ('穿孔纸票', '半圆孔旁印着「返程」，站名被撕掉了', '家里说这是坐车用的票'),
    'ruler': ('折叠铜尺', '合页内侧刻着一排山形记号，最长的刻痕旁有个叉', '家里说这把尺量过坡上的风向架'),
    'wrapper': ('蓝鸟糖纸', '背面压着一只展开翅膀的鸟，右下角沾着蜡', '家里说以前能在窗边看到这样的鸟'),
}


def inherit(game):
    owners = sorted(game.people, key=lambda n: (game._roll(n, '家中旧物', hour=8), n))
    game.data['keepsakes'] = {
        key: {'owner': n, 'state': 'pocket', 'reverse': REVERSE[key][game._roll(key, '旧物背面', hour=8) % 2]}
        for key, n in zip(ITEMS, owners)
    }


# Extra details are fixed when a new world is seeded, before anybody decides to look.
REVERSE = {
    'ticket': ('背面的铅笔字是「库房」；找不到日期', '背面有一道褪成浅灰的圆戳，字迹辨不清'),
    'ruler': ('合页下还有「维修」两字，没刻地点', '合页合起来时，三道刻痕恰好重合'),
    'wrapper': ('把折角摊平能看见一行配料数，印刷地已经缺了', '折里面的鸟纹相反，像是反复压印过'),
}


def free_at_break(game, name):
    p = game.people[name]
    return (p['shift'] not in ON_DUTY and p['energy'] >= 36 and name not in game.data['site_crew']
            and '校准' not in p['activity'] and '盲校台报到' not in p['activity'])


def approach(game, left, right):
    positions = {n: p['route'][-1] for n,p in game.people.items()}
    # Either party can step closer. Take the shorter clear aisle; ties leave the witness in place.
    best = None
    for mover, stationary in ((left,right), (right,left)):
        busy = [pos for n,pos in positions.items() if n != mover]
        path = route_beside(positions[mover], positions[stationary], busy, game.data['mapVersion'])
        if path and (best is None or len(path) < len(best[1])):
            best = mover, path
            if len(path) == 1:
                break
    return best


def walk_up(game, walk):
    mover, path = walk
    game.people[mover]['route'].extend(path[1:])


def record_positions(game, event):
    paths = [game.people[n]['route'] for n in (event['from'], event['to'])]
    event['positions'] = [path[-1].copy() for path in paths]
    event['approach'] = [[p.copy() for p in path] for path in paths]


def meeting(game):
    for key, case in game.data.get('keepsakes', {}).items():
        if case['state'] != 'pocket':
            continue
        owner = case['owner']
        p = game.people[owner]
        if not free_at_break(game, owner):
            continue
        if game._roll(owner, '想起口袋里的' + key, hour=13) >= p['energy'] - p['concern'] // 2:
            continue
        peers = [n for n, q in game.people.items() if n != owner and q['place'] == p['place']
                 and free_at_break(game, n)]
        if not peers:
            continue
        options = []
        for peer in peers:
            walk = approach(game, owner, peer)
            if not walk:
                continue
            mover, path = walk
            person = game.people[mover]
            distance = len(path) - 1
            effort = distance if person['energy'] < 50 or person['debt'] else distance // 2
            familiarity = p['trust'].get(peer, 48) + game._roll(peer, '能托付' + owner, hour=13)//5
            options.append((familiarity - effort, peer, walk))
        if options:
            _, peer, walk = max(options, key=lambda opt: opt[:2])
            return key, peer, walk
    return None


def followup(game):
    for key, c in game.data.get('keepsakes', {}).items():
        if c['state'] == 'introduced':
            owner, reader = c['owner'], c['reader']
            if (game.people[owner]['place'] == game.people[reader]['place']
                    and free_at_break(game, owner) and free_at_break(game, reader)):
                walk = approach(game, owner, reader)
                if walk:
                    return 'inspect', key, reader, walk
            if game.day >= c['introducedDay'] + 2 or game.day == game.term_days:
                return 'miss', key, reader, None
        if c['state'] == 'post':
            for n in sorted(game.people, key=lambda n: (game._roll(n, '先问签名人' + key, hour=13), n)):
                p = game.people[n]
                if n in (c['owner'], c['witness']) or c['decision'] not in p['heard'] or not free_at_break(game, n):
                    continue
                # Nobody sees who else read a posting. The first actual enquiry opens this one inspection.
                interest = p['concern'] + p['trust'].get(c['witness'], 48)//4 - p['debt']*8
                if stated_interest(game, n, key, c['decision']):
                    interest += 15
                if game._roll(n, '想看实物'+key, hour=13) < interest:
                    return 'ask', key, n, None
    return None


def hours(game):
    if game.hour == 12 and (followup(game) or meeting(game)):
        return (13,)
    if game.hour == 14 and any(c['state'] in ('seen', 'asked', 'inspected')
                              for c in game.data.get('keepsakes', {}).values()):
        return (15,)
    return ()


def lunch(game):
    plan = followup(game)
    if plan:
        action, key, reader, walk = plan
        c = game.data['keepsakes'][key]
        owner = c['owner']
        item = ITEMS[key][0]
        if action == 'ask':
            ask = game._letter(reader, c['witness'], f'我在板上读了你署名的{item}记录。'
                               '我想把原物翻过来看看，有没有别的字或记号？方便请物主自己决定吗？',
                               'keepsake_ask', because=c['decision'], keepsake=key, keepsakeAction='ask')
            initiative = stated_interest(game, reader, key, c['decision'])
            if initiative:
                ask['followedUpOn'] = initiative
            c.update(state='asked', asked=ask['id'], reader=reader)
            return
        if action == 'miss':
            event = game._letter(owner, reader, f'你托人问的{item}还在我这里。到这班还没凑出一起看的空档，我没有交出原物。',
                                 'keepsake_miss', because=c['introduction'])
            c['state'] = 'missed'
        else:
            walk_up(game, walk)
            p = game.people[owner]
            trusts_reader = p['trust'].get(reader, 48) + p['energy']//3 - p['concern']//4
            if game._roll(owner, '让人翻面'+key, hour=13) < trusts_reader:
                event = game._talk(owner, reader, f'把{item}放在桌上，让你亲手翻看。翻过来才看见，{c["reverse"]}。',
                                   'keepsake_inspect')
                record_positions(game, event)
                c.update(state='inspected', inspected=event['id'])
            else:
                event = game._talk(owner, reader, f'我知道你托人问过{item}，这次不想拿出来。摘录里没有的我也不愿代证。', 'keepsake_declined')
                c['state'] = 'declined'
        event.update(keepsake=key, keepsakeAction={'missed':'miss', 'inspected':'inspect', 'declined':'decline'}[c['state']],
                     because=c['introduction'])
        return

    meeting_now = meeting(game)
    if not meeting_now:
        return
    key, peer, walk = meeting_now
    walk_up(game, walk)
    c = game.data['keepsakes'][key]
    n = c['owner']
    item, mark, family = ITEMS[key]
    p = game.people[n]
    consent = p['trust'].get(peer, 48) + p['trust'].get('市长', 50) - p['concern'] >= 48
    limit = '要是登记，只写你看见的刻印。' if consent else '家里的事先留在咱俩这儿。'
    event = game._talk(n, peer, f'把{item}递给你看：{mark}。{family}。{limit}', 'keepsake_seen')
    event.update(keepsake=key, keepsakeAction='show')
    record_positions(game, event)
    c.update(state='seen', witness=peer, consent=consent, seen=event['id'], place=p['place'])


def decide(game):
    for key, c in game.data['keepsakes'].items():
        if c['state'] == 'asked':
            witness, reader = c['witness'], c['reader']
            p = game.people[witness]
            item = ITEMS[key][0]
            # The signed extract discloses the witness, never the owner's identity or private family story.
            response = game._letter(witness, reader, f'我只为自己看见的{item}刻印签过字。翻面得物主亲自同意。',
                                    'keepsake_answer', because=c['asked'], keepsake=key, keepsakeAction='answer')
            willing = p['trust'].get(reader, 48) + p['energy']//3 - p['concern']//5
            if game.day < game.term_days and p['shift'] not in ON_DUTY and game._roll(witness, '帮忙问物主'+key, hour=15) < willing:
                forward = game._letter(witness, c['owner'], f'{reader}读了我的署名记录，想亲手翻看{item}。'
                                       '若午休碰见，你自己决定；我没有把你的名字告诉对方。',
                                       'keepsake_intro', because=response['id'], keepsake=key, keepsakeAction='introduce')
                c.update(state='introduced', introduction=forward['id'], introducedDay=game.day)
            else:
                c['state'] = 'answered'
            continue
        if c['state'] == 'inspected':
            reader = c['reader']
            text = f'我上次只读到{c["witness"]}的摘录。这回亲手翻过{ITEMS[key][0]}，{c["reverse"]}。'
            p = game.people[reader]
            # An update belongs to its author; it can remain private even after a public appeal.
            target = '市长' if (p['trust'].get('市长', 50) - p['debt']*6
                               > game._roll(reader, '署名补记'+key, hour=15)) else c['witness']
            proof = game._letter(reader, target, text, 'keepsake_update', because=c['inspected'],
                                 keepsake=key, keepsakeAction='update')
            c.update(state='settled', update=proof['id'])
            continue
        if c['state'] != 'seen':
            continue
        n = c['witness']
        p = game.people[n]
        item, mark, _ = ITEMS[key]
        offer = c['consent'] and p['shift'] not in ON_DUTY and (
            p['trust'].get('市长', 50) + p['energy']//3 - p['debt']*8 > game._roll(n, '具名登记'+key, hour=15))
        if offer:
            entry = f'我在{c["place"]}亲眼看过{item}：{mark}。来历和年代没有核过。'
            event = game._letter(n, '市长', entry + '持有人同意只登记实物特征。可把我的署名记录贴在本层；若封存，请给我一张收据。', 'keepsake_offer', itemName=item)
            c.update(state='offered', entry=entry, offered=event['id'])
        else:
            text = '你嘱咐私下留着，我没往外传。' if not c['consent'] else '我把刻印记在自己本子里，这次不具名递交。'
            event = game._letter(n, c['owner'], text, 'keepsake_kept')
            c.update(state='kept', withheld=event['id'])
        event.update(keepsake=key, keepsakeAction='offer' if offer else 'keep', because=c['seen'])


def orders(game):
    return [dict(id=f'keepsake/{key}/{act}', label=label + ITEMS[key][0] + '的署名记录')
            for key, c in game.data.get('keepsakes', {}).items() if c['state'] == 'offered'
            for act, label in [('post', '本层张贴'), ('file', '封存')]]


def file_entry(game, key, act, boards):
    c = game.data['keepsakes'][key]
    witness = c['witness']
    if act == 'post':
        board = boards[ROSTER[witness]['部门']]
        event = game._post('市长', witness + '具名记录：' + c['entry'], 'notice')
        event.update(to=board, postedAt=board)
    else:
        event = game._letter('市长', witness, f'{ITEMS[key][0]}的署名记录已收入私档。', 'keepsake_filed')
    event.update(keepsake=key, keepsakeAction=act, because=c['offered'])
    c.update(state=act, decision=event['id'])
    if act == 'file':
        acknowledge(game, c, event, '我收到市长交给我的旧物封存收据，署名记录按我同意的方式入档了。')


def acknowledge(game, case, event, text):
    if 'proof' in case:
        return
    witness = case['witness']
    game._remember(witness, 'kept_word', text, event['id'], observed_at=(game.day, game.time))
    person = game.people[witness]
    person['trust']['市长'] = min(100, person['trust'].get('市长', 50) + 5)
    case['proof'] = event['id']


def read(game, name, post):
    key = post['keepsake']
    case = game.data['keepsakes'][key]
    e = game._event('decision', name, '', '我读到'+case['witness']+'署名的'+ITEMS[key][0]+'特征摘录。',
                    place=game.people[name]['place'], keepsake=key, keepsakeAction='read', because=post['id'])
    if name == case['witness']:
        acknowledge(game, case, e, '我当面对了公示：市长只贴我同意的实物特征和我的署名，没有刊出持有人或家里的传言。')


def answer(game, name, text, thread):
    cases = game.data.get('keepsakes', {})
    keys = [k for k in cases if ITEMS[k][0] in text]
    if not keys and thread and any(word in text for word in ('实物','原件','来历','目击','亲眼','旧物','刻印','登记')):
        keys = list(dict.fromkeys(e['keepsake'] for e in thread if e.get('keepsake') in cases))
    if len(keys) != 1:
        return None
    key = keys[0]
    c = cases[key]
    item, marking, _ = ITEMS[key]
    memory = game.people[name]['memory']
    sources = {m['source'] for m in memory}
    if any(word in text for word in ('同意', '误引', '授权', '更正')):
        for note in reversed(memory):
            event = game.data['log'][int(note['source'][1:])-1]
            if event.get('keepsake') != key:
                continue
            if note['tag'] == 'keepsake_own_scope':
                return note['text'], note['source']
            if note['tag'] == 'notice' and event.get('keepsakeAction') == 'correct_public':
                return event['from']+'在本层贴过这句更正：“'+event['text']+'”我只能转述，不能替本人授权。', event['id']
        if name == c['owner'] and c.get('seen') in sources:
            answer = '我当时只同意登记实物特征。' if c['consent'] else '我当时只同意私下看。'
            return answer + '没有授权公开物主身份或家里的传闻。', c['seen']
        if c.get('withheld') in sources and name == c.get('witness'):
            return '我没有递交署名记录，没有同意用我的名字公开登记。', c['withheld']
        if c.get('offered') in sources and name == c.get('witness'):
            return '我署名时只登记眼见的实物特征，没有授权公开家里传闻。', c['offered']
        notice = next((m for m in reversed(memory) if m['tag']=='notice' and item in m['text']), None)
        if notice:
            return '我读过本层的通告，没有亲自见证别人是怎样授权的。', notice['source']
        return '我手上没有这件物品的本人授权记录。', None
    if name == c.get('witness') and c.get('proof') in sources and any(w in text for w in ('登记', '封存', '市长办', '张贴', '处理')):
        proof = next(m for m in reversed(memory) if m['source'] == c['proof'] and m['tag'] == 'kept_word')
        return proof['text'], proof['source']
    if c['owner'] == name:
        return f'{item}是我自己收着的。实物上能认出的是：{marking}。家里传的来历没有核过。', c.get('seen')
    if c.get('inspected') in sources:
        return f'我亲手翻看了{item}，{c["reverse"]}。仅凭这个不能定年代。', c['inspected']
    if c.get('seen') in sources:
        if not c['consent']:
            return '我答应过持有人私下留存，不能替人公开家里的口述。', c['seen']
        return f'我亲眼看了{item}：{marking}。我只为自己看到的特征作证。', c['seen']
    if c.get('decision') in game.people[name]['heard']:
        return f'我读过{c["witness"]}署名的{item}摘录，没有亲手看过原物。', c['decision']
    reported = next((m for m in reversed(memory) if m['tag'] in ('notice_relay','hearsay') and item in m['text']), None)
    if reported:
        e = game.data['log'][int(reported['source'][1:])-1]
        if e['to']==name:
            return f'{e["from"]}跟我提过{item}，我自己没有看过实物。', e['id']
    return f'我没有关于{item}的亲见记录，也没有读过署名摘录。', None
