"""Read an actual two-person invitation, its answer, and any later evidence of fulfillment."""
import re

from bunker.pixel.society import requested_day
from bunker.simulation.world import ROSTER


def answer(game, name, text):
    if not re.search(r'约定|邀约|赴约|邀请|约的事|约好了|答应了|约你|约他|约她', text):
        return None
    others = [n for n in ROSTER if n != name and n in text]
    if len(others) != 1 or not re.search(r'[？?]|后来|结果|答应|怎么|去了|办了|成了|赴约',text):
        return None
    other = others[0]
    memory = game.people[name]['memory']
    day = requested_day(text, game.day)
    invitations = [m for m in memory if m['tag'] == 'invited' and other in m['participants']
                   and (day is None or m['day'] == day)]
    if not invitations:
        return None  # The dinner, workshop or shift may use a different kind of invitation.
    if len(invitations) > 1 and not re.search(r'上次|刚才|最近|最后',text):
        return f'我和{other}有不止一次路上邀约。你问哪一天那次？',None
    offer = invitations[-1]
    event = game.data['log'][int(offer['source'][1:])-1]
    replies = [m for m in memory if m['tag'] in ('accepted','declined') and other in m['participants']]
    for reply in reversed(replies):
        e = game.data['log'][int(reply['source'][1:])-1]
        # Earlier saves did not include a parent on the answer. Require the same
        # walk, exact minute, and reversed speakers in that case.
        old_pair = (not e.get('because') and e['day']==event['day'] and e['time']==event['time']
                    and (e['from'],e['to'])==(event['to'],event['from']) and e.get('positions')==list(reversed(event.get('positions',[]))))
        if e.get('because') != event['id'] and not old_pair:
            continue
        extra = re.search(r'(?:帮我|替我)([^。？?；;，,]{2,26})',text)
        prefix = f'你另提的“{extra[1]}”没有排进这张约定。' if extra and extra[1] not in event['text'] else ''
        if reply['tag'] == 'declined':
            return prefix + f"第{e['day']}天{e['time']}，{e['from']}当时说：“{e['text']}”这次邀约没有接下。", e['id']
        for m in reversed(memory):
            if m['tag'] not in ('reliable','waited','missed','sent:missed'):
                continue
            result = game.data['log'][int(m['source'][1:])-1]
            if result.get('because') == e['id']:
                return prefix + f"后来我自己记的是：{m['text']}", result['id']
        return prefix + f"当时{e['from']}答应的是：“{e['text']}”我手里还没有一起办完的记录。", e['id']
    return f"我记得那次邀请：“{event['text']}”目前这份记录只能确认有人开口邀请。", event['id']
