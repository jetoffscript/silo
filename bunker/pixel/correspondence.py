"""Reply inside a named resident's own correspondence with the mayor."""
import re


DATE_WORDS = re.compile(r'(?P<quote>“[^”]*”|「[^」]*」|『[^』]*』|"[^"]*"|‘[^’]*’)|(?P<before>前天)|(?P<offset>[昨今明])(?P<part>[天日早晨晚夜])')


def anchor_dates(text, written_day, reading_day):
    if written_day == reading_day:
        return text
    def absolute(match):
        if match['quote']:
            return match[0]
        if match['before']:
            return f'第{written_day - 2}天'
        day = written_day + {'昨': -1, '今': 0, '明': 1}[match['offset']]
        part = {'早': '早上', '晨': '早上', '晚': '晚上', '夜': '夜里'}.get(match['part'], '')
        return f'第{day}天{part}'
    return DATE_WORDS.sub(absolute, text)


def addressed_letter(game, name, source):
    if isinstance(source, str) and re.fullmatch(r'c[1-9]\d{0,8}', source):
        index = int(source[1:]) - 1
        if index < len(game.data['log']):
            parent = game.data['log'][index]
            if parent['kind'] == 'letter' and parent['from'] == name and parent['to'] == '市长':
                return parent
    raise ValueError('请从这位居民寄给市长的原信上回复。')


def history(game, name, parent):
    letters = []
    while parent and parent['kind'] == 'letter' and {parent['from'],parent['to']} == {name,'市长'}:
        letters.append(parent)
        source = parent.get('replyTo')
        if not source:
            break
        index = int(source[1:]) - 1
        if index < 0 or index >= int(parent['id'][1:]) - 1:
            break
        parent = game.data['log'][index]
    return letters


def relay_in_thread(game, name, chain):
    ids = {e['id'] for e in chain}
    return next((r for r in game.data['delegations']
                 if r['sender'] == name and r.get('intent') in ids), None)


def request_receipt(game, message, chain):
    text = message['text']
    if (not re.search(r'投(?:了|出去|完)|寄(?:出|好|完)|有(?:了)?(?:后续|结果|进展)|办(?:完|好)', text)
            or not re.search(r'给我(?:回|写)|回我|告诉我|通知我|跟我说|捎个回音', text)
            or re.search(r'不(?:必|用|要|需要)|别|[“「『"]', text)):
        return None
    row = relay_in_thread(game, message['to'], chain)
    if not row:
        return '你想要哪封转交信的回条？请在我答复代寄的那封信上回我。', None
    if row['status'] != 'scheduled':
        return answer(game, message['to'], chain, '这封后来寄出了吗？')
    if row.get('receiptRequest'):
        return '我已经把你的回条请求夹在这封信里了。', row['receiptRequest']
    p = game.people[row['sender']]
    if p['trust'].get('市长', 50) < 35 or (p['debt'] >= 2 and p['energy'] < 38):
        return '我会照原定的安排投信，另外给你写回条这件事，我这班先不接。', row['intent']
    row['receiptRequest'] = message['source']
    return f"等我亲手投给{row['target']}，我再给你回条。", row['intent']


def send_receipts(game):
    for row in game.data['delegations']:
        if row['status'] != 'sent' or not row.get('receiptRequest') or row.get('receipt'):
            continue
        proof = game.data['log'][int(row['delivery'][1:]) - 1]
        text = f"你等的回条：第{proof['day']}天{proof['time']}，我把“{row['words']}”投给了{row['target']}。"
        note = game._letter(row['sender'], '市长', text, 'delivery_receipt', because=proof['id'],
                            replyTo=row['receiptRequest'], deliveryReceipt=True)
        row['receipt'] = note['id']


def answer(game, name, chain, question):
    if not chain:
        return None
    if re.search(r'原话|原信|刚才.{0,6}说(?:了)?什么|再念一遍', question):
        last = chain[0]
        return f"我第{last['day']}天{last['time']}给你的原话是：“{last['text']}”", last['id']
    if not re.search(r'后来|办了|办到|寄了|寄出|送到|投了|收到没|办完|怎么样|什么结果', question):
        return None
    match = relay_in_thread(game, name, chain)
    if match:
        status = match['status']
        if status == 'sent':
            proof = game.data['log'][int(match['delivery'][1:])-1]
            return (f"第{proof['day']}天{proof['time']}我已经把那封投给{match['target']}。"
                    f"寄出去的原话是：“{match['words']}”"), proof['id']
        proof = game.data['log'][int(match['intent'][1:])-1]
        text = '我还没投出去。' if status == 'scheduled' else '我当时这样回复的：'
        return text + proof['text'], proof['id']
    return None
