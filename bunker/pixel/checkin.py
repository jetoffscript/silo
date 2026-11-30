"""A mayor can invite one resident to talk about something from their own day."""
import json
import re

from bunker.agents.inference import action_text, split_priority
from bunker.agents.memory import shorten
from bunker.pixel.pursuits import aim
from bunker.pixel.society import ON_DUTY, requested_day
from bunker.simulation.world import ROSTER


# A feeling directs attention to the resident's own outcomes. Ordinary
# invitations can draw on any personally recorded action, including new ones.
GOOD = {'paid','cover','reliable','exchange','shared_tool','pattern_made','pattern_used',
        'pattern_reviewed','table_trial_used','repair','filter_done'}
HARD = {'overtime','waited','waited_exchange','missed_copy','dry'}
INVITE = re.compile(r'聊(?:两句|一会|会儿|聊|一聊|点别的)|想(?:和|跟)我聊|心情(?:如何|怎么样|好|和|还|怎)'
                    r'|(?:开心|高兴|松了口气|烦心|发愁|不公平).{0,5}(?:事|小事)|说一件.{0,8}小事')
DECLINE = '这次先不聊'


def reply(game, name, text, chain):
    if not INVITE.search(text) or any(n != name and n in text for n in game.people):
        return None
    if re.search(r'亲眼|亲自|真的|是否|当时在哪|签(?:过|了)吗|转告|帮我问|听说', text):
        return None
    person = game.people[name]
    day = requested_day(text, game.day)
    comparing = '昨天' in text and '今天' in text
    recent = re.search(r'最近|这两天|这几天',text)
    direction = -1 if re.search(r'烦心|发愁|不公平',text) else 1 if re.search(r'开心|高兴|松了口气',text) else 0
    spoken = {m['because'] for m in chain if m['from'] == name and m.get('because')}
    records = {}
    for note in reversed(person['memory']):
        tag = note['tag']
        if (note['basis'] != '亲历' or note['source'] in spoken or not note.get('place')
                or day is not None and note['day'] != day or recent and game.day-note['day'] > 2):
            continue
        if direction > 0 and tag not in GOOD or direction < 0 and tag not in HARD:
            continue
        records.setdefault(tag.partition('_')[0], note)
    # A plain arrival stamp is less worth retelling than a task with a result.
    selected = sorted(records.values(), key=lambda n:n['tag'] in ('worked','arrived'))[:3]
    choices = {shorten(n['text'],36):n for n in selected}
    selection = '本地规则'
    if not choices:
        if day is not None and not comparing:
            return f'第{day}天我没记下特别想提的这类事。', None, selection
        if direction < 0:
            return '这会儿我说不出一件自己遇上的委屈。', None, selection
        return f"这会儿我在{person['place']}。有空我还想{aim(name)}。", None, selection
    pick = DECLINE if person['shift'] in ON_DUTY and person['energy'] < 40 else next(iter(choices))
    if game.decider:
        packet = dict(本人=name, 岗位=ROSTER[name]['岗位'], 地点=person['place'], 工作侧重=person['priority'],
                      市长的问候=text, 我的近况={title:note['text'] for title,note in choices.items()},
                      可选行动=[*choices, DECLINE])
        try:
            messages = [dict(role='system',content='市长私下同你闲聊。选择一件自己愿意提起的亲身经历，也可以不谈。只选一个原选项。'),
                        dict(role='user',content=json.dumps(packet,ensure_ascii=False))]
            raw = game.decider(messages, game._roll(name, '闲聊'+text))
            selected = action_text(split_priority(raw)[0]) if isinstance(raw,str) else None
            if selected in choices or selected == DECLINE:
                pick = selected
                selection = game.model_label + '选择'
            else:
                selection = '本地规则（模型选择无效）'
        except Exception:
            selection = '本地规则（模型未能应答）'
    if pick == DECLINE:
        return '我想先顾手上的事，改天有空再聊。', None, selection
    note = choices[pick]
    when = '今天' if note['day']==game.day else '昨天' if note['day']==game.day-1 else f"第{note['day']}天"
    answer = f"{when}在{note['place']}，{note['text']}"
    if comparing:
        answer += f"今天这会儿我在{person['place']}，{person['activity'].rstrip('。')}。"
    return answer, note['source'], selection
