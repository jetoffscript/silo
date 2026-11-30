"""Choose a relevant page of this person's own notebook before answering a fact question."""
from collections import Counter
import json
import math
import re

from bunker.agents.inference import action_text, split_priority
from bunker.agents.memory import shorten, terms
from bunker.pixel.society import requested_day
from bunker.simulation.world import ROSTER


# Ordinary speech and the vocabulary printed on the docket can name the same thing.
EQUIVALENTS = (
    ('卡住','卡死','卡滞'), ('水表','量水','巡水','测水','核水','水位'),
    ('样纸','小样','纸样','样品'), ('散席','晚桌','碰头桌'),
    ('没赶上','没办成','未兑现','爽约','失约'), ('工签','工单','报修单'),
)
COMMON = set('自己 本人 个人 你们 你说 这件 那件 当时 时候 那台 这台 东西 什么 事情 记录 亲眼 真的 早上 上午 早班 昨晚 昨天 今天 到底 没有 有人 那个 后来 处理 觉得 后来 看到 知道 过没 能不 有没有'.split())
UNVERIFIED = '我手上没有核实这件事的原件。这句话是你刚写来的，我还不能替别人证实。'


def normalized(text):
    for words in EQUIVALENTS:
        for alias in words[1:]:
            text = text.replace(alias, words[0])
    return text


def tokens(s):
    return {tok for tok in terms(normalized(s)) if len(tok) >= 2 and tok not in COMMON}


def candidates(person, question, today, speaker):
    asked = tokens(question)
    named = [n for n in ROSTER if n != speaker and n in question]
    target_day = requested_day(question,today)
    pool = []
    seen = set()
    for note in reversed(person['memory']):
        if note['source'] in seen or note['basis'] == '市长来信' or note['tag'].startswith('sent:letter'):
            continue
        if target_day is not None and note['day'] != target_day:
            continue
        if named and not all(n in note['text'] or n in note['participants'] for n in named):
            continue
        seen.add(note['source'])
        pool.append((note,tokens(note['text'])))
    df = Counter(word for _, words in pool for word in words)
    ranked = []
    for note, words in pool:
        common = words & asked
        if not common:
            continue
        # A role, a common salutation or a shared place does not corroborate a new item.
        score = sum(1 + math.log((len(pool) + 1) / (df[w] + 1)) for w in common)
        concept = any(group[0] in common for group in EQUIVALENTS)
        if len(common) < 2 and not concept:
            continue
        ranked.append((score, note))
    ranked.sort(key=lambda row: row[0], reverse=True)
    return [note for _,note in ranked[:3]]


def reply(game, who, text):
    if not re.search(r'[？?]|有没有|有没|是否|吗|么[。！]?$',text):
        return None
    if re.search(r'建议|意见|你怎么看|你觉得|如果是你|你希望|你喜欢|有什么想法|想听你的看法',text):
        return None
    person = game.people[who]
    others = [n for n in ROSTER if n != who and n in text]
    historical = re.search(r'昨|前天|第\d+天|早上.*(?:当时|那会)|那天|上次', text)
    if not others and not historical and re.search(r'欠休|欠我|欠你|轮休|补休',text) and re.search(r'几班|多少班|欠多少|还欠几',text):
        balance = person['debt']
        entry = next((m for m in reversed(person['memory']) if m['tag'] in ('paid','overtime','damage')),None)
        answer = f"我的轮休簿上现在还有{balance}班没还。" if balance else '我刚看了自己的轮休簿，目前没有欠班。'
        return answer,entry['source'] if entry else None
    if not others and not historical and re.search(r'精力|还有多少力气|你累不累|你累吗',text):
        energy = person['energy']
        feeling = '这班走下来我想歇脚。' if energy < 40 else '我还能把手里的班做完。' if energy < 70 else '这会儿我还挺有劲。'
        return (f'我现在精力{energy}。' if re.search(r'多少|几点|几分|数值',text) else '') + feeling, None
    if re.search(r'愿意|肯不肯|想不想',text) and re.search(r'加班|借班|留台|轮班',text):
        if person['assignment']:
            return f"我手上有排班单。现在我在{person['place']}；等晚上交班再看我有没有接下。", None
        return f"我手上没有那张加班单。我还照{person['place']}的班走；要商量借班，得先看什么时候能回来。", None
    if re.search(r'(?:库房|仓房|库存|架上|仓库).{0,8}(?:有|剩|放着|还剩)',text):
        # A shift ticket and a resident's letter are not an inventory count.
        return '我手里没有这件货的盘点单，数量还没核过。', None
    notes = candidates(person,text,game.day,who)
    if not notes:
        return UNVERIFIED,None
    selected = notes[0]
    if game.decider and len(notes) > 1:
        options = {f"引这条：{shorten(n['text'],72)}":n for n in notes}
        unsure = '说明我不能核实'
        menu = sorted([*options,unsure], key=lambda k:game._roll(who,'原件'+k))
        packet = dict(本人=who,来信=text,可选行动=menu)
        messages = [dict(role='system',content='你是收信的居民。选一条能回答市长问题的本人记录。没有一条能作证就说明不能核实。只输出一个可选行动。'),
                    dict(role='user',content=json.dumps(packet,ensure_ascii=False))]
        try:
            raw = game.decider(messages,game._roll(who,'选回信原件'+text))
            choice = action_text(split_priority(raw)[0]) if isinstance(raw,str) else ''
            if choice == unsure:
                return UNVERIFIED,None
            selected = options.get(choice,selected)
        except Exception:
            pass
    if (re.search(r'亲眼|自己看见|(?:你|本人)(?:当时)?在场|本人看过',text)
            and selected['basis'] in ('公开原文','约定或意向','居民来信','亲读','转述')):
        detail = shorten(selected['text'], 180).rstrip('。')
        return (f"第{selected['day']}天我有一条{selected['basis']}的记录：“{detail}”。"
                "我没有亲历记录能确认后来是否办成。", selected['source'])
    intro = {'亲历':'我在场，自己记下的是', '本人去信':'我当时亲自写的是',
             '亲读':'我亲自读到的是', '转述':'这是别人告诉我的'}.get(selected['basis'],'我手上留的一条是')
    return f"第{selected['day']}天{selected.get('time','')}，{intro}：“{shorten(selected['text'],180)}”",selected['source']
