"""One dated follow-up on the morning desk, backed by the mayor's mail or a public object."""


def morning_lead(game, job):
    d = game.data
    if game.day == 1 or game.hour > 9 or d['outcome'] or d['resolution'] or d['petition']:
        return None
    if game.hour >= 9:
        for event in reversed(d['log']):
            if event['day'] < game.day:
                break
            if event.get('tag') == 'lamp_test' and event['to'] == '市长':
                return dict(text=event['text'], source=event['id'], label='看刚到的验收回信')
    for vow in reversed(d['pledges']):
        if vow['due'] != game.day:
            continue
        original = d['log'][int(vow['source'][1:])-1]
        if original['day'] < game.day and original['from'] == '市长':
            task = '补休' if vow['kind'] == 'rest' else '回原岗'
            return dict(text=f"你答应{vow['to']}今天{task}。晚班要凭实际签收核对。", source=original['id'], label='翻出原话')
    for table in reversed(d['tables']):
        poster = d['log'][int(table['source'][1:])-1]
        if table['day'] == game.day and poster['day'] < game.day and not table['finished']:
            return dict(text=f"你昨天留了{table['place']}的晚桌。约的是今天19时。", source=poster['id'], label='看邀请')
    for lamp in reversed(d['workshop']):
        age = game.day - lamp.get('madeDay', game.day)
        last_use = lamp.get('lastUse')
        if last_use and last_use.get('day') == game.day - 1:
            return dict(text=f"{lamp['makers']}修的手灯昨天用来复测{last_use['job']}。现在留在检修台。",
                        source=last_use['source'], object='bench-lamps', slip=lamp['source'], label='查看检修台')
        if not last_use and (age in (1, 4) or any(w in job for w in ('照明','应急灯'))):
            if age == 1:
                text = f"{lamp['makers']}昨晚试亮了一盏手灯，已签名挂在工具间。"
            else:
                text = f"{lamp['makers']}的手灯已挂架{age}天，签条上还没有取用记录。"
            return dict(text=text, source=lamp['source'], object='lamp-rack', slip=lamp['source'], label='看灯架签条')
    return None
