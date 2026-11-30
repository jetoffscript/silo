"""Reopen a real, personally received relief request by private correspondence."""
import re

from bunker.pixel.waterwork import CREW
from bunker.simulation.world import ROSTER


def source(game, key):
    return game.data['log'][int(key[1:]) - 1]


def relay_to(game, name, request):
    # Even on an old save, require the copy that this worker actually received.
    for m in reversed(game.people[name]['memory']):
        if m['tag'] == 'relay':
            letter = source(game, m['source'])
            if letter.get('because') == request['ask'] and letter['to'] == name:
                return letter
    return None


def report_missing_date(game, request, refusal):
    broker, requester, h = request['broker'], request['requester'], request['helper']
    msg = game._letter(
        broker, requester, f'{h}没有签。是我转问时漏写了日期，我这边没为你找到接手人。', 'no_cover', because=refusal['id']
    )
    if game.data.get('peerRelief') and ask_peer(game, request, msg):
        return
    if game.hour < 16 or request['due'] > game.day:
        place = ROSTER[requester]['地点']
        game._letter(
            requester,
            '市长',
            f'我托{broker}问过{h}，转去的单少了日期，{h}没签。我原来要第{request["due"]}天18时在{place}交班。'
            f'若仍打算放我补休，可以私信{h}，请对方按这个时刻向我本人核班。',
            'relief_question',
            because=msg['id'],
            coverAction='needs_date',
            contact=h,
            due=request['due'],
            place=place,
        )


def ask_peer(game, request, report):
    applicant, helper = request['requester'], request['helper']
    person = game.people[applicant]
    due = request['due']
    if timed_out(game, due) or not person['debt']:
        return False
    if not any(m['tag'] == 'ask_relief' and m['source'] == request['ask'] for m in person['memory']):
        return False
    trust = person['trust'].get(helper, 48)
    met = person['contacts'].get(helper, -3) >= game.day - 2
    if trust < 56 and not (met and trust >= 48):
        return False
    note = game._letter(applicant, helper,
                        f"听{request['broker']}说转去的单上少了日期。我还有{person['debt']}班欠休。"
                        f"我原单上写的是第{due}天18时，在{ROSTER[applicant]['地点']}只交一班。你接得了吗？",
                        'peer_date', because=report['id'], originalRequest=request['ask'], coverAction='peer_date')
    request['peerDate'] = note['id']
    return True


def answer_peer_letters(game):
    """A recipient opens a complete shift request at their next decision point."""
    if not game.data.get('peerRelief'):
        return
    for request in game.data['relief']:
        note = request.get('peerDate')
        if not note or request.get('peerRead') or request['status'] != 'unclear' or request.get('bargain'):
            continue
        helper, applicant, due = request['helper'], request['requester'], request['due']
        person = game.people[helper]
        if not any(m['source'] == note and m['tag'] == 'peer_date' for m in person['memory']):
            continue
        if not relay_to(game, helper, request):
            continue
        if timed_out(game, due):
            # Missing a deadline does not manufacture a signed shift or a reply.
            request['peerRead'] = 'late'
            continue
        why = refusal_reason(person, person['trust'].get(applicant, 48))
        if not why:
            why = commitment(game, helper, due, request)
        if not why and person['energy'] < 48:
            why = '这班还得留给自己歇脚'
        if why:
            response = game._letter(helper, applicant, f'日期我核清了，但我{why}。这班我不签，你别等我。',
                                    'declined', because=note, coverAction='peer_declined')
            request.update(status='declined', peerRead=response['id'])
        else:
            _, request['peerRead'] = sign(game, request, note)


def date_in(text, written):
    exact = re.search(r'第\s*(\d{1,2}|[一二三四五六七八九十])\s*[天日]', text)
    if exact:
        return int(exact[1]) if exact[1].isdigit() else '一二三四五六七八九十'.index(exact[1]) + 1
    if re.search(r'明[天早晚日]', text):
        return written + 1
    if re.search(r'今[天早晚日]|本日', text):
        return written
    return None


def timed_out(game, due):
    return (game.day, game.hour) >= (due, 18)


def wrong_hour(text):
    recorded = re.finditer(
        r'(今晚|明晚|晚上|傍晚|下午|上午|早上|晚)?\s*(\d{1,2}|[一二两三四五六七八九十]{1,3})'
        r'(?:[:：](\d{2})|[时点](半|一刻|三刻|[零一二三四五六七八九十\d]+分)?)',
        text,
    )
    for period, hour, minute, part in (m.groups() for m in recorded):
        evening = hour in ('18', '十八') and period not in ('上午', '早上')
        evening |= hour in ('6', '六') and period in ('今晚', '明晚', '晚上', '傍晚', '下午', '晚')
        if not evening or minute not in (None, '00') or part not in (None, '零分', '00分'):
            return True
    return False


def prior_obligation(game, name, due, request):
    p = game.people[name]
    other = next(
        (
            r
            for r in game.data['relief']
            if r is not request
            and r.get('helper') == name
            and r['due'] == due
            and r['status'] in ('signed', 'working')
        ),
        None,
    )
    if other:
        return f'已经答应{other["requester"]}接这班'
    if p['plan'] and p['plan']['due'] == due:
        return f'先前已经约好同{p["plan"]["other"]}碰面'
    dinner = game.data['dinner'] or {}
    if (
        dinner.get('day') == due
        and dinner.get('state') == 'accepted'
        and name in (dinner['host'], dinner['guest'])
    ):
        other = dinner['guest'] if name == dinner['host'] else dinner['host']
        return f'先前答应跟{other}一起吃晚饭'
    if any(t.get('host') == name and t['day'] == due and not t['finished'] for t in game.data['tables']):
        return '亲自约了晚桌，还要过去开桌'
    return ''


def commitment(game, name, due, request):
    p = game.people[name]
    reason = prior_obligation(game, name, due, request)
    if reason:
        return reason
    if due == game.day:
        if (
            name in CREW
            and game.data['support'] == 'water'
            and not game.data['support_used']
            and game.hour >= 14
        ):
            return '收了清渠支援单，18时得去渠口'
        if p['assignment']:
            return '这一班的借调单还在我手里'
    return ''


def known_result(game, request):
    status = request['status']
    if status == 'done':
        proof = next(
            (
                e
                for e in reversed(game.data['log'])
                if e.get('socialAction') == 'covered' and e.get('because') == request.get('reply')
            ),
            None,
        )
        if proof:
            return f"第{proof['day']}天{proof['time']}我到{proof['place']}亲手签了交班簿。", proof['id']
        return '我手头这份旧簿没留下能与这封回签核对的现场收据。', request.get('reply')
    if status == 'failed':
        fail = next(
            (
                m
                for m in reversed(game.people[request['helper']]['memory'])
                if m['tag'] == 'sent:failed_cover'
                and source(game, m['source']).get('because') == request.get('reply')
            ),
            None,
        )
        if fail:
            return fail['text'], fail['source']
    if status == 'signed':
        return f"我已回签第{request['due']}天18时替{request['requester']}，还要当面交簿才算。", request['reply']
    return None


def refusal_reason(worker, trust):
    if worker['debt']:
        return f'自己的轮休簿还欠{worker["debt"]}班'
    if worker['energy'] < 36:
        return f'只剩{worker["energy"]}精力，得先歇一班'
    if trust < 40:
        return '还不放心凭这次转问替人接岗'
    if worker['grievance'] >= 4:
        return '手头还有几次交班的旧账要理清'
    return ''


def sign(game, r, link):
    n, h = r['requester'], r['helper']
    place = ROSTER[n]['地点']
    signed = game._letter(
        h, n, f'我回签第{r["due"]}天18时，到{place}替你接一班。到场交簿才销欠休。', 'volunteer', because=link, coverAction='agreed'
    )
    r.update(status='signed', reply=signed['id'], confirmedByMail=True)
    return f'我已经回签给{n}，第{r["due"]}天18时去{place}。换班得看我们两人的现场签收。', signed['id']


def close_counter(game, r, text, link):
    b = r['bargain']
    b['state'] = 'closed'
    r['status'] = 'declined'
    closed = game._letter(r['helper'], r['requester'], text, 'relief_terms', because=link)
    b['closed'] = closed['id']
    return text, closed['id']


def expire_terms(game):
    for r in game.data['relief']:
        b = r.get('bargain', {})
        if b.get('state') == 'countered' and timed_out(game, b['alternative']):
            close_counter(game, r, '改期还没敲定，18时点名已过。我没有签这班。', b['counter'])


def answer_counter(game, r, msg):
    term = r['bargain']
    due = term['alternative']
    text = msg['text']
    if re.search(r'如果|假如|要是|是不是|是否|能不能|能否|可不可以|听说|[?？“「『"]', text):
        if term['state'] == 'countered':
            return f'改到第{due}天18时还在商量。你明确同意或不同意后，我才回原申请人。', term['counter']
        return known_result(game, r)
    no = re.search(r'不(?:同意|接受|必|用|改)|别改|不行|取消|照原|算了', text)
    yes = re.search(r'同意|接受|可以改|就按|那就|改到.{0,16}吧|好[，。！!]', text)
    if not yes and not no:
        return None
    if term['state'] != 'countered':
        return known_result(game, r) or ('这张改期询问已经收回。', term.get('closed', term['counter']))
    if no or timed_out(game, due):
        return close_counter(game, r, f'这次改期已收回，第{due}天也不占班。', msg['source'])
    written = source(game, msg['source'])['day']
    specified = date_in(text, written)
    if specified is not None and specified != due or wrong_hour(text):
        return f'我提的是第{due}天18时。你写的时刻跟我的还价不一致，我先不签。', term['counter']
    n, h = r['requester'], r['helper']
    reason = commitment(game, h, due, r)
    if reason or game.people[h]['debt'] or game.people[h]['energy'] < 38:
        return close_counter(game, r, f'我刚重新核班，{reason or "我得先还自己的工时"}。不能再签这个改期。', msg['source'])
    question = game._letter(
        h, n, f'原来那班我赶不上。市长同意协商，改到第{due}天18时交簿，你自己能等到那班吗？', 'relief_counter', because=msg['source']
    )
    already = any(
        other is not r and other.get('requester') == n and other['due'] == due and other['status'] == 'signed'
        for other in game.data['relief']
    )
    applicant = game.people[n]
    if not applicant['debt'] or already or applicant['trust'].get(h, 48) < 40:
        term['state'] = 'closed'
        r['status'] = 'declined'
        why = '欠休已经销了' if not applicant['debt'] else '那班已有回签' if already else '我想另找熟悉的接手人'
        decision = game._letter(n, h, f'{why}，我不改约了。', 'relief_terms', because=question['id'])
        term['closed'] = decision['id']
        return f'{n}本人回信说“{decision["text"]}”第{due}天没有签成。', decision['id']
    decision = game._letter(
        n, h, f'我愿意等到第{due}天18时。就这一班，还是在{ROSTER[n]["地点"]}交簿。', 'relief_terms', because=question['id']
    )
    term.update(state='agreed', ownerReply=decision['id'])
    r['due'] = due
    return sign(game, r, decision['id'])


def answer(game, name, msg, chain):
    text = msg['text']
    if not msg.get('source'):
        return None
    records = [r for r in game.data['relief'] if r.get('helper') == name and r.get('kind') != 'filter']
    if chain:
        ids = {e.get('because') for e in chain if e['from'] == name}
        for r in reversed(records):
            bargain = r.get('bargain', {})
            if bargain.get('alternative') and bargain['counter'] in ids:
                handled = answer_counter(game, r, msg)
                if handled:
                    return handled
            if r.get('reply') in ids and r.get('reply') and re.search(r'办完|办到|签收|后来|怎么样|兑现|到场|结果', text):
                return known_result(game, r)
    if not re.search(r'替班|代班|顶班|接班|换班|接一班|顶一班|代一班|核班|(?:替|帮|给).{1,18}(?:班|岗)', text):
        return None
    named = [n for n in game.people if n != name and n in text]
    if len(named) == 1 and re.search(r'后来|办完|办到了|兑现|已经.{0,15}[签接顶]|接过班|有没有.{0,12}[签接顶]', text):
        asked_day = date_in(text, source(game, msg['source'])['day'])
        matches = [
            r
            for r in records
            if r['requester'] == named[0]
            and (asked_day is None or asked_day == r['due'])
            and relay_to(game, name, r)
        ]
        if matches:
            r = matches[-1]
            return known_result(game, r) or ('我收到的是托问。关于这班，我没有已经到岗的签收记录。', relay_to(game, name, r)['id'])
        return None
    if not re.search(r'请|麻烦|能(?:不能|否|替|帮|给)|愿(?:不愿|意)|可以(?:替|帮|吗)|肯(?:不肯|替)|行吗|行不行', text):
        return None
    if re.search(r'假如|如果|要是', text):
        return '这是在问假设，还没有回签或改动哪一班。', None
    if re.search(r'听说|是不是.*过|为什么|为何|已经|到底|有没有|[“「『"]|不用|不要|别替', text):
        return None
    if len(named) != 1:
        return '要核哪一位本人的代班？请写一位申请人和要交接的日期。', None
    who = named[0]
    if not re.search(
        r'(?:替|代|帮|给)' + re.escape(who) + r'|' + re.escape(who) + r'.{0,10}(?:那班|这班|代班|替班|核班)', text
    ):
        return None
    matches = [r for r in records if r['requester'] == who and relay_to(game, name, r)]
    if not matches:
        return f'我手上没有{who}托人转来的代班单。要请本人先把岗位和班次告诉我，我没有替你排班。', None
    written = source(game, msg['source'])['day']
    day = date_in(text, written)
    if day is None:
        return '我需要明确是哪一天的18时交班。这封询问还没有签下。', None
    r = next((r for r in reversed(matches) if r['due'] == day), None)
    if not r:
        return f'我收到的转问里没有第{day}天这班的确认，不能据此改日期。', None
    previous = known_result(game, r)
    if previous:
        return previous
    relay = relay_to(game, name, r)
    if timed_out(game, day):
        return f'第{day}天18时的点名已经结束，我不能补签过去的班。', relay['id']
    places = {p['地点'] for p in ROSTER.values()} | {'下层泵房', '中层水渠', '上层资料室', '中层食堂', '下层检修台'}
    elsewhere = text.replace(ROSTER[who]['地点'], '')
    if any(place in elsewhere for place in places):
        return f'给我的原单写的是{ROSTER[who]["地点"]}。你另提的地点要再核，我没有改签。', relay['id']
    if r.get('bargain'):
        b = r['bargain']
        if b['state'] == 'countered':
            return f'我提过改到第{b["alternative"]}天18时。要改的话，直接回这封信确认，我再问{who}本人。', b['counter']
        return '之前这次商量已经结束，我没有再占这班。', b.get('counter', relay['id'])
    if r['status'] not in ('unclear', 'declined'):
        return '这班还得等原来双方核对，我没有另签一份。', relay['id']
    if wrong_hour(text):
        return '这张原岗单要在18时交接。你另写的时刻办不了同一班。', relay['id']
    confirm = game._letter(name, who, f'市长来信说是第{day}天18时。你本人仍需要这班，在原岗交簿吗？', 'check', because=msg['source'])
    if not game.people[who]['debt']:
        reply = game._letter(who, name, '我的欠休已经还了。这张不用再找人。', 'relief_terms', because=confirm['id'])
        return f'{who}本人回信，欠休已经还了。这张不用签。', reply['id']
    verified = game._letter(
        who, name, f'是我托问的第{day}天18时，在{ROSTER[who]["地点"]}接一班。', 'verified', because=confirm['id']
    )
    worker = game.people[name]
    trust = min(worker['trust'].get(who, 48), worker['trust'].get('市长', 50))
    why = refusal_reason(worker, trust)
    if why:
        refusal = game._letter(name, who, f'时刻核清了。我{why}，这次不接，也不另约。', 'declined', because=verified['id'])
        r['bargain'] = dict(state='declined', counter=refusal['id'])
        r['status'] = 'declined'
        return refusal['text'], refusal['id']
    why = commitment(game, name, day, r)
    if not why and worker['energy'] < 48:
        why = f'这班精力只剩{worker["energy"]}，需要先歇一晚'
    if why:
        alt = day + 1
        if alt > 10 or trust < 46 or commitment(game, name, alt, r):
            no = game._letter(name, who, f'我{why}，没有我能另签的空班。', 'declined', because=verified['id'])
            r.update(status='declined', bargain=dict(state='declined', counter=no['id']))
            return no['text'], no['id']
        text = f'我{why}。我能提的是第{alt}天18时到{ROSTER[who]["地点"]}。你同意改期的话，回这封信，我还得问{who}本人。'
        note = game._event(
            'decision', name, '', text, place=worker['place'], because=verified['id'], coverAction='counter'
        )
        game._remember(name, 'relief_counter_intent', text, note['id'])
        r['bargain'] = dict(state='countered', original=day, alternative=alt, counter=note['id'])
        r['status'] = 'countered'
        return text, note['id']
    return sign(game, r, verified['id'])
