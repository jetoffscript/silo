"""What one worker can say about the repair register and competing uses of a crew."""
import json
import re

from bunker.agents.inference import action_text, split_priority
from bunker.pixel.society import requested_day


def remember_register(game, report):
    for name, person in game.people.items():
        if person['place'] == '下层检修台':
            game._remember(name, 'bench_count', f"我在检修台点名时读到待修{report['facilityRecord']['count']}件。", report['id'])


def bench_total(game, name, question):
    if not (re.search(r'检修|工单|工签|待修|维修|修理架', question)
            and re.search(r'件数|数量|多少|几件|剩几|还剩|待修数', question)):
        return None
    target = requested_day(question, game.day)
    for note in reversed(game.people[name]['memory']):
        if target is not None and note['day'] != target:
            continue
        event = game.data['log'][int(note['source'][1:]) - 1]
        record = event.get('facilityRecord', {})
        if record.get('kind') not in ('roll', 'opening') or type(record.get('count')) is not int:
            continue
        if note['tag'] == 'bench_count' or event['from'] == name:
            count = record['count']
            kind = '我在检修台读过点名结算' if note['tag'] == 'bench_count' else '我给你写过开班数'
            return f"第{event['day']}天{event['time']}，{kind}，当时待修{count}件。这是我手里最近的一笔。", event['id']
    return '我手头没有这次检修台账的件数。请看检修台送给你的点名结算。', None


LEVEL = re.compile(r'(?:剩|读到|实测|复测)(\d+)格')


def last_reading(game, name, day=None):
    for note in reversed(game.people[name]['memory']):
        if note['tag'] not in ('dry','water','filter_witness') or (day is not None and note['day'] != day):
            continue
        match = LEVEL.search(note['text'])
        if not match:
            continue
        event = game.data['log'][int(note['source'][1:]) - 1]
        if event['kind'] == 'letter' and event['to'] == name:
            how = event['from'] + '写来，说水表是'
        else:
            how = '我在渠边记下水表是'
        value = int(match[1])
        return note, value, f"第{note['day']}天{note['time']}，{how}{value}格。"
    return None


def water_level(game, name, question):
    if not (re.search(r'水[位量表尺]|渠口|渠边|蓄水|储水', question)
            and re.search(r'几格|多少格|多高|读数是多少|还剩多少', question)):
        return None
    record = last_reading(game, name, requested_day(question, game.day))
    if not record:
        return '我自己的记录里没有这次水尺读数。', None
    note, _, citation = record
    return citation, note['source']


def opinion(game, name, question):
    if not (re.search(r'建议|担心|你希望|你的看法|你怎么看|先.{0,3}哪|你觉得|怎么选|押哪边|优先', question)
            and re.search(r'清渠|清滤|刮滤网|清滤网|保水|保供水', question)
            and re.search(r'补休|还休|轮休|回去睡', question)):
        return None
    person = game.people[name]
    reading = last_reading(game, name)
    if reading and game.day - reading[0]['day'] > 1:
        reading = None
    fatigue = person['debt']
    check = '先核对水尺和替岗簿。我需要知道两边今天实际有谁接班。'
    options = {'先核对': (check, None)}
    if reading:
        note, level, citation = reading
        options['先清渠'] = ('我想先清渠。' + citation + '我担心下次交班水不够。', note['source'])
        options['先核对'] = ('我想先核对。' + citation + '要派人清滤，我想先把下一班的数跟这次对一下。', note['source'])
    if fatigue:
        note = next((m for m in reversed(person['memory']) if m['tag'] in ('overtime', 'damage', 'paid')), None)
        options['先补休'] = (f"我想先补休。我自己的簿上还欠{fatigue}班，怕下次借人又把替岗推后。", note['source'] if note else None)
    fallback = '先清渠' if reading and level <= 1 else '先补休' if fatigue else '先核对'
    selected = fallback
    if game.decider and len(options) > 1:
        packet = {'本人': name, '值班侧重': person['priority'], '精力': person['energy'], '市长来信': question,
                  '自己能据以回答的话': [text for text, _ in options.values()], '可选行动': list(options)}
        messages = [{'role':'system','content':'你是这位居民。按自己的经历和眼下的担忧回答市长的取舍问题。选择一种意见，只写原选项。'},
                    {'role':'user','content':json.dumps(packet, ensure_ascii=False)}]
        try:
            raw = game.decider(messages, game._roll(name, '支援取舍'+question))
            choice = action_text(split_priority(raw)[0]) if isinstance(raw, str) else None
            if choice in options:
                selected = choice
        except Exception:
            pass
    return options[selected]
