"""Answer questions about a public posting using only the resident's own evidence."""
import re

from bunker.agents.memory import shorten


def bulletin_answer(person, question, today):
    if not re.search(r'通告|公告|告示|通知栏|换班板.*张贴', question):
        return None
    if not re.search(r'[？?]|知道|亲眼|看[过见到]|听[过到说]|转告|说了什么|写了什么|哪里|谁说|念给', question):
        return None
    day = today - 1 if '昨天' in question else today if '今天' in question else None
    notes = [note for note in person['memory']
             if note['tag'] in ('notice', 'notice_relay') and (day is None or note['day']==day)]
    if not notes:
        return '我这边没有读过这份通告的记录，也没记到有人把原话转给我。', None
    quoted = re.findall(r'[「“]([^」”]+)[」”]',question)
    if quoted:
        notes = [note for note in notes if any(part in note['text'] for part in quoted)]
        if not notes:
            return '我手里记下的通告里找不到你问的那段原话。', None
    latest = notes[-1]
    return f"我记的是第{latest['day']}天：{shorten(latest['text'],200)}", latest['source']
