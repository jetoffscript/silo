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
