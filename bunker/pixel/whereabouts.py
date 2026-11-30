"""Each resident keeps their own stamped stops. Quiet shifts count, hearsay does not."""
import re

from bunker.pixel.society import requested_day


def stamp(game, *, old_save=False):
    minute = game.minute % 60
    for person in game.people.values():
        if old_save and 'whereabouts' in person:
            continue
        rows = person.setdefault('whereabouts', [])
        if rows and (rows[-1]['day'],rows[-1]['hour'],rows[-1].get('minute', 0)) == (game.day,game.hour,minute):
            continue
        rows.append(dict(day=game.day,hour=game.hour,place=person['place'],activity=person['activity'],assignment=person['assignment'],shift=person['shift']))
        if minute:
            rows[-1]['minute'] = minute


def answer(game, name, text, parent=None):
    if re.search(r'为什么(?:没有|没|不)去|为何(?:没有|没|不)去',text) and re.search(r'修泵|借班|借调|检修台',text):
        day = requested_day(text,game.day) or game.day
        check = next((r for r in game.people[name]['whereabouts'] if r['day']==day and r['hour']==9), None)
        if check and check.get('assignment') == '':
            return f"我没有收到第{day}天白班的借调单。09:00点名时我在{check['place']}，{check['activity']}。", None
    locates_self = re.search(r'(?:你|本人)[^，。；;！!？?]{0,20}(?:在哪|在什么地方|去了哪|去过哪|在哪里|人呢|待在哪)|'
                             r'(?:今天|昨日|昨天|刚才|上午|下午|中午|夜里)[^，。；;！!？?]{0,8}(?:你)?在哪儿?(?:值班|上班|签到|工作)', text)
    asks_duty = re.search(r'你[^，。；;！!？?]{0,16}在[^，。；;！!？?]{1,14}(?:值班|上班|开工|当班|工作|签到).{0,5}(?:吗|么|[？?])|'
                          r'你.{0,8}(?:当时|上午|下午).{0,8}在.{1,14}(?:吗|么|[？?])', text)
    if not locates_self and not asks_duty:
        return None
    # These ask about another person's timing or plans, not this person's actual position.
    if re.search(r'你(?:知道|听说|看见|见到|记得谁)|你(?:希望|打算|计划|想去哪)|如果|假如', text):
        return None
    if re.search(r'明天|明早|明晚|后天|下周', text):
        return '那一班还没走到。我的在岗簿只能核对已经到过的地方。', None
    day = requested_day(text,game.day)
    if day is None:
        day = parent['day'] if parent and '当时' in text else game.day
    rows = [r for r in game.people[name]['whereabouts'] if r['day'] == day]
    exact = re.search(r'(?<!\d)(\d{1,2})[:：](\d{2})(?!\d)', text)
    if exact:
        rows = [r for r in rows if r['hour'] == int(exact[1]) and int(exact[2]) == r.get('minute', 0)]
    elif re.search(r'上午|早上|早班|午前|午饭前',text):
        rows = [r for r in rows if r['hour'] < 12]
    elif '中午' in text:
        rows = [r for r in rows if r['hour'] == 12]
    elif re.search(r'下午|午后',text):
        rows = [r for r in rows if 12 < r['hour'] < 18]
    elif re.search(r'晚上|傍晚|晚班|昨晚|今晚',text):
        rows = [r for r in rows if r['hour'] >= 18]
    elif re.search(r'现在|此刻|这会儿|这时',text):
        rows = rows[-1:] if day == game.day else []
    elif parent and '当时' in text:
        rows = [r for r in rows if f"{r['hour']:02d}:{r.get('minute', 0):02d}" == parent['time']]
    if not rows:
        return f'我的在岗簿没有第{day}天所问时段的位置记录，不能确认那时在哪儿。', None
    stops = '；'.join(f"{r['hour']:02d}:{r.get('minute', 0):02d}在{r['place']}，{r['activity']}" for r in rows)
    return f'翻我自己第{day}天的在岗簿：{stops}。', None
