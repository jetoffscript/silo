"""Reply inside a named resident's own correspondence with the mayor."""
import re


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


def answer(game, name, chain, question):
    if not chain:
        return None
    if re.search(r'原话|原信|刚才.{0,6}说(?:了)?什么|再念一遍', question):
        last = chain[0]
        return f"我第{last['day']}天{last['time']}给你的原话是：“{last['text']}”", last['id']
    if not re.search(r'后来|办了|办到|寄了|寄出|送到|投了|收到没|办完|怎么样|什么结果', question):
        return None
    ids = {e['id'] for e in chain}
    match = next((r for r in game.data['delegations'] if r['sender'] == name and r.get('intent') in ids), None)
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
