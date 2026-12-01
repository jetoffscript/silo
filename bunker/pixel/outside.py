"""A resident can discuss the outside, and can choose to pursue an actual record afterwards."""
import re

from bunker.pixel.society import ON_DUTY


def evidence(game, name, specific, items):
    cases = game.data.get('keepsakes', {})
    seen_post, heard = None, None
    for note in reversed(game.people[name]['memory']):
        tag = note['tag']
        if tag not in ('keepsake_seen', 'keepsake_inspect', 'notice', 'notice_relay', 'hearsay'):
            continue
        event = game.data['log'][int(note['source'][1:]) - 1]
        key = event.get('keepsake')
        if tag in ('notice_relay', 'hearsay') and event['to'] == name and heard is None:
            mentioned = [k for k in cases if items[k][0] in event['text']]
            if len(mentioned) == 1 and specific in (None, mentioned[0]):
                key = mentioned[0]
                heard = (f"我只听{event['from']}提过{items[key][0]}。", event['id'], key, 'heard')
            continue
        if key not in cases or specific not in (None, key):
            continue
        item = items[key][0]
        if tag == 'notice' and event.get('keepsakeAction') == 'post' and seen_post is None:
            seen_post = (f"我读过{cases[key]['witness']}署名的{item}摘录。", event['id'], key, 'read')
        elif tag in ('keepsake_seen', 'keepsake_inspect') and cases[key]['consent']:
            # Knowing about a private meeting does not imply permission to repeat it.
            detail = f"我亲手翻看过{item}。" if tag == 'keepsake_inspect' and event['to'] == name else f"我见过{item}上的刻印。"
            return detail, event['id'], key, 'seen'
    return seen_post or heard or ('', None, None, None)


def opinion(game, name, text, chain, items):
    if not re.search(r'地堡外|外面|出去(?:看看|看一眼|清洁|[吗么])|走出地堡', text):
        return None
    if not re.search(r'你.{0,14}(?:想|愿意|好奇|敢)|你对外面.{0,5}(?:怎么看|怎么想)|^(?:想|愿意|敢).{0,8}出去.{0,4}[吗么？?]', text):
        return None
    if re.search(r'如果|假如|要是|他们.{0,6}想出去|出去.{0,5}(?:中层|上层|下层|食堂|工具间)', text):
        return None
    if any(re.search(r'你(?:觉得|认为|看)' + re.escape(other) + r'.{0,3}(?:想|敢|愿)', text) for other in game.people if other != name):
        return None
    person = game.people[name]
    cases = game.data.get('keepsakes', {})
    named = [k for k in cases if items[k][0] in text]
    if len(named) > 1:
        return None
    specific = named[0] if named else next((e['keepsake'] for e in chain if e.get('keepsake') in cases), None)
    clue, source, key, kind = evidence(game, name, specific, items)
    # These are the resident's preferences and current obligations. The mayor's
    # premise, and stories or objects this person hasn't encountered, add no evidence.
    curiosity = person['concern'] + (3 if kind == 'heard' else 9 if kind else 0) - person['debt'] * 4
    open_to_mayor = person['trust'].get('市长', 50)
    if open_to_mayor < 42:
        stance, answer = 'private', '这件事我想自己留着想。'
        clue, source = '', None
    elif curiosity < 39 or person['shift'] in ON_DUTY and person['energy'] < 45:
        stance, answer = 'stay', '我眼下想留在地堡把手上的班交好。'
    elif curiosity >= 57:
        stance, answer = 'curious', '说想看是想看。我想有一天自己看看外面，再说我相信什么。'
    else:
        stance, answer = 'verify', '我更想先把来历查明白，再决定自己想不想出去。'
    metadata = dict(outsideStance=stance)
    if kind == 'read' and stance in ('curious', 'verify') and cases[key]['state'] == 'post':
        answer += '下次午休要是腾得出空，我想问问署名人能不能见见原物。'
        metadata['outsideInquiry'] = key
    if clue:
        answer = clue + '它还说明不了外面今天是什么样。' + answer
    return answer, source, metadata


def stated_interest(game, name, key, post):
    """Only an expressed interest in this posting can weigh on a later free break."""
    for note in reversed(game.people[name]['memory']):
        if game.day - note['day'] > 2:
            break
        if note['tag'] == 'sent:letter':
            reply = game.data['log'][int(note['source'][1:]) - 1]
            if reply.get('outsideInquiry') == key and reply.get('because') == post:
                return reply['id']
    return None
