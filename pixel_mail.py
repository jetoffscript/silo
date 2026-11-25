"""Compose a resident reply from that resident's own correspondence and observations."""
import json
import re
from difflib import SequenceMatcher


def restates_question(letter, reply):
    if not re.search(r'[？?]|吗[。！]?$', letter.strip()):
        return False

    def normalized(s):
        s = re.sub(r'^市长[，,：:\s]*', '', s.strip())
        return re.sub(r'[\W_]', '', s.replace('您','你'))

    lhs, rhs = normalized(letter), normalized(reply)
    if lhs == rhs:
        return True
    return ('？' in reply or '?' in reply) and SequenceMatcher(None,lhs,rhs).ratio() > .86


def compose(respond, name, letter, context):
    # Keep the inbound question separate from recall, otherwise it can appear twice.
    notes = [str(item) for item in context if str(item).strip() != letter.strip()]
    messages = [
        {'role':'system','content':f'你是{name}。只依据自己的经历，用一句话回复市长。'},
        {'role':'user','content':json.dumps([notes,letter],ensure_ascii=False)},
    ]
    answer = respond(messages).strip()
    if restates_question(letter,answer):
        messages.extend([
            {'role':'assistant','content':answer},
            {'role':'user','content':'请直接回答刚才的问题，用你手上的一条具体记录作答。没有记录就说还没核实。'},
        ])
        answer = respond(messages).strip()
        if restates_question(letter,answer):
            return ''
    return answer


def physical_request(letter, place):
    """A note about moving a thing cannot serve as the actual transfer."""
    if re.search(r'转告|转达|捎话|原话|昨天|昨晚|前天|是否已经|有没有|放在哪|放到哪', letter):
        return None
    move = re.search(r'(?:把|将)(?P<item>[^，。：:？！?]{1,28}?)(?:放[到在进回]|送[到去回]|拿[到去回]|搬[到去进回]|带[到去回])', letter)
    if not move:
        pickup = re.search(r'(?:去|到)[^。！？，,；;]{1,24}?(?:找|跟|向|从)[^。！？，,；;]{1,12}?(?:领(?!完)|领取|取回|借走|拿取)([^。！？，,；;]{1,20})', letter)
        if not pickup:
            return None
        item = pickup[1].strip('“”「」 ')
        return f'我知道你让本人去领“{item}”。我现在在{place}，领用簿上没有这件实物的交接单，仍未领取。'
    item = move['item'].strip('「」“” ')
    return f'我在{place}，还没有这趟运送“{item}”的交接单。要去哪里跟谁领件？'
