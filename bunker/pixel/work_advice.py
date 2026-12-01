"""What one worker can say about the repair register and competing uses of a crew."""
import json
import re

from bunker.agents.inference import action_text, split_priority
from bunker.pixel.society import requested_day
from bunker.pixel.training import latest_check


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


def personal_repairs(game, name, question, chain, asked_day):
    """Distinguish a worker's signed batch from a named hands-on repair."""
    count_question = re.search(
        r'(?:你|您)(?:今天|今早|昨天|昨日|前天|第\d{1,2}天|这班|这一班|自己|本人|亲自|实际|一共|总共|到底|独立|经手)*'
        r'(?:签|销)(?:了|过|完)?(?:几|多少)(?:件|张)(?:工单|工签|单子|检修单)?[？?。！!，, ]*$', question)
    if not count_question:
        return None
    work_context = any(e.get('facilityRecord') or e.get('tag') == 'lamp_test' for e in chain)
    if chain and not work_context and not re.search(r'工单|工签|检修单', question):
        return None
    day = requested_day(question, game.day)
    if day is None:
        parent = next((e for e in chain if e.get('facilityRecord') or e.get('tag') == 'lamp_test'), None)
        day = parent['day'] if parent else asked_day
    signed = []
    lamp = []
    for note in game.people[name]['memory']:
        if note['day'] != day or note['tag'] not in ('bench_signature', 'sent:lamp_test'):
            continue
        row = game.data['log'][int(note['source'][1:]) - 1]
        if row['from'] != name:
            continue
        if note['tag'] == 'bench_signature' and row.get('repairs'):
            signed.append(row)
        elif row.get('tag') == 'lamp_test' and row.get('because'):
            lamp.append(row)
    if signed:
        total = sum(item['count'] for row in signed for item in row['repairs'])
        answer = f"第{day}天的检修台验收簿上，我签了{total}件。"
        source = signed[-1]['id']
    else:
        answer = f"第{day}天，检修台的签单记录里没有我署名的工签。"
        source = None
    check, job = latest_check(game, game.people[name], day)
    if check and check['from'] == name:
        answer += f"我在泵房给{job}签了1件复测。"
        source = source or check['id']
    if lamp:
        answer += f"我自己用手灯复测销了{len(lamp)}件，给你寄过回报。"
        source = source or lamp[-1]['because']
    return answer, source


def intake_answer(game, name, question, chain):
    """Explain the actual dispatch behind a morning letter, in its author's voice."""
    original = next((e for e in chain if e["from"] == name and not e.get("wearFault") and
                     e.get("facilityRecord", {}).get("kind") == "opening"), None)
    if not original:
        return None
    reason_question = re.search(r"为什[么麼]|为何|怎么排|怎样排|什么依据|什么原因", question)
    bare_reason = question.strip("？?。 ") in ("为什么", "为何", "什么原因", "什么依据")
    scheduling = re.search(r"先查|先修|先接|排工|排序|排班|这批|这一批|这单|这张单", question)
    slip_id = original.get("intakeSlip")
    if not slip_id:
        if reason_question and (scheduling or bare_reason):
            return (f"我按本班的验收安排给你报了工：{original['text']}我手里没有另外的改排通知。", original["id"])
        return None
    if not any(n["tag"] == "intake_slip" and n["source"] == slip_id for n in game.people[name]["memory"]):
        return None
    slip = game.data["log"][int(slip_id[1:])-1]
    reason, _, batch = slip["text"].partition("请接")
    title = batch.removesuffix("这批。")
    reading = "巡水" in reason
    water_question = bool(re.search(r"水位|水尺|巡水|水表|几格|多少格", question))
    if water_question and not reading:
        return None
    if water_question and not re.search(r"先查|先修|先接|排工", question):
        day = requested_day(question, game.day)
        if day is not None and day != slip["day"] - 1:
            return None
    source_question = re.search(r"谁告诉|谁转|听谁|从哪.{0,3}(?:知道|得知)|亲眼|亲自|自己量", question)
    about_batch = title in question or scheduling
    water_request = water_question and re.search(r"几格|多少|读数|几时|几点|谁|亲眼|亲自|量的|听说|哪天", question)
    if not (water_request or (reason_question and (about_batch or bare_reason))
            or (source_question and (about_batch or len(question.strip("？?。")) <= 10))):
        return None
    account = reason.replace("昨天", f"第{slip['day']-1}天").replace("今天", "这班")
    return (f"第{slip['day']}天{slip['time']}，{slip['from']}把接工单转给我，上面写着“{account}”"
            f"我依据这张单接的是{title}。", slip_id)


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
    day = requested_day(question, game.day)
    record = last_reading(game, name, day)
    for slip in reversed(game.people[name]['memory']):
        if slip['tag'] != 'intake_slip' or '巡水' not in slip['text']:
            continue
        observed = slip['day'] - 1
        if day is not None and day != observed:
            continue
        if record and record[0]['day'] >= observed:
            break
        reading = LEVEL.search(slip['text'])
        if reading:
            return f"值班登记台转给我的接工单记的是第{observed}天巡水{reading[1]}格。", slip['source']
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
