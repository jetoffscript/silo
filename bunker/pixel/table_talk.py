"""People can compare only the records they personally brought to an open table."""
import json

from bunker.agents.inference import action_text, split_priority
from bunker.agents.memory import shorten, terms
from bunker.simulation.world import ROSTER


# These records describe work the owner did, witnessed, or read in public.
SHAREABLE = {'dry', 'worked', 'overtime', 'paid', 'repair', 'agreement', 'received_key', 'cover',
             'filter_done', 'shared_tool', 'tool_check', 'tool_pickup', 'broken', 'clean'}
TOPICS = (('灯', '照明', '暗', '亮度', '线路'), ('水渠', '水表', '滤网', '灌溉', '水位', '旁通'),
          ('欠休', '补休', '轮休', '替岗', '休息'), ('交班', '钥匙', '归建', '借班', '借调', '借一班'),
          ('吃饭', '晚餐', '豆荚', '热汤'), ('工单', '检修件', '销单', '积压'))


def related(notes, agenda, day):
    query = terms(agenda)
    domains = [group for group in TOPICS if any(word in agenda for word in group)]
    choices = []
    sources = set()
    for note in reversed(notes):
        if note['tag'] not in SHAREABLE or note['source'] in sources or day - note['day'] > 3:
            continue
        matches = sum(any(word in note['text'] for word in group) for group in domains)
        overlap = len(query & terms(note['text']))
        if not matches and (domains or overlap < 2):
            continue
        choices.append((matches, overlap, note['day'], note))
        sources.add(note['source'])
    return [item[-1] for item in sorted(choices, key=lambda i:i[:3], reverse=True)[:3]]


def select_account(game, speaker, agenda, choices, sheet, previous):
    titles = {'agreement':'我读过的借班约定', 'dry':'我记下的水位', 'worked':'我的到岗记录',
              'overtime':'我欠下的轮休', 'paid':'我领到的补休', 'repair':'我验过的工单',
              'received_key':'我接钥匙的记录', 'cover':'我的替班签收', 'filter_done':'我清滤后的读数',
              'shared_tool':'我签的灯架条', 'tool_check':'我查过的灯架', 'tool_pickup':'我的取灯记录',
              'broken':'我没等到的安排', 'clean':'我的清渠记录'}
    labels = {}
    for note in choices:
        label = '念出' + titles[note['tag']]
        if label in labels:
            label += f"（第{note['day']}天{note['time']}，{note['source']}）"
        labels[label] = note
    unknown, listen = '说明我没有核实', '先听别人说'
    def menu_key(label):
        # A clearer label for the same record must not move its menu position.
        key = '读出' + labels[label]['source'] if label in labels else label
        return game._roll(speaker, sheet['id'] + key), key
    options = sorted([*labels, unknown, listen], key=menu_key)
    fallback = next(iter(labels), unknown)
    p = game.people[speaker]
    payload = {'本人':speaker, '岗位':ROSTER[speaker]['岗位'], '侧重':p['priority'], '地点':p['place'],
               '桌上的问题':agenda, '我可以公开的记录':{k:v['text'] for k,v in labels.items()}, '可选行动':options}
    if previous:
        payload['我刚在桌边听到'] = previous['from'] + '：' + previous['text']
    selected, backend = fallback, '本地规则'
    if game.decider:
        messages = [
            {'role':'system','content':'你是地堡居民。有人在桌边问起一件事。只根据自己的记录决定读哪一份、说明没有核实，或先听别人说。只输出一个可选行动。'},
            {'role':'user','content':json.dumps(payload, ensure_ascii=False)},
        ]
        try:
            raw = game.decider(messages, game._roll(speaker, sheet['id'] + '桌边开口'))
            action = action_text(split_priority(raw)[0]) if isinstance(raw, str) else ''
            if action in options:
                selected, backend = action, game.model_label + '决策'
            else:
                backend = '本地规则（模型选择无效）'
        except Exception:
            backend = '本地规则（模型未能应答）'
    chosen_record = labels.get(selected)
    description = ('读出自己的这条记录：“' + shorten(chosen_record['text'], 100) + '”') if chosen_record else selected
    proof = game._event('decision', speaker, '', '桌边轮到我。我选了' + description + '。', place=p['place'],
                        tableAction='choice', because=sheet['id'], backend=backend, selected=selected)
    game._remember(speaker, 'table_choice', proof['text'], proof['id'])
    return selected, chosen_record, backend


def share_experience(game, people, sheet, agenda):
    records = {n:related(game.people[n]['memory'], agenda, game.day) for n in people}
    speaker = max(people, key=lambda n: (bool(records[n]), game.people[n]['concern'], n))
    other = max((n for n in people if n != speaker), key=lambda n: (game.people[speaker]['trust'].get(n, 48), n))
    previous = previous_note = None
    for sender, recipient in ((speaker, other), (other, speaker)):
        selected, note, backend = select_account(game, sender, agenda, records[sender], sheet, previous)
        if selected == '先听别人说':
            continue
        if note:
            if previous_note and note['source'] == previous_note['source']:
                text = '我手里也是这同一份。两个人读到的，原件只有一张。'
            else:
                lead = '我这边还有另一份：' if previous_note else '我手边有一条能对上的记录：'
                text = lead + shorten(note['text'], 140)
            source = note['source']
        elif previous_note:
            text = '我之前没核过这件事，今天听到的是你带来的这份。'
            source = previous['id']
        elif previous:
            text = '那就先空着。这桌听了一圈，我这里也没能核实。'
            source = previous['id']
        else:
            text = f'你们问“{shorten(agenda,60)}”。我手上没有跟这件事对得上的记录。'
            source = sheet['because']
        event = game._talk(sender, recipient, text, 'table_talk')
        event.update(because=source, audience=list(people), tableAction='response' if previous else 'account',
                     sheet=sheet['id'], backend=backend)
        if previous:
            event['inReplyTo'] = previous['id']
        game.people[sender]['contacts'][recipient] = game.day
        for listener in people:
            if listener != sender:
                game.people[listener]['contacts'][sender] = game.day
            if listener not in (sender, recipient):
                game._remember(listener, 'table_talk', f"{sender}在晚桌上说：{text}", event['id'])
        previous, previous_note = event, note
