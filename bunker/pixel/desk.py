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
    if game.hour < 9 and d['loan_mode'] == 'extend' and game.day <= d['loan_end']:
        paper = next((e for e in reversed(d['log']) if e.get('loanMode') == 'extend'
                      and e['from'] == '市长' and e.get('loanEnd') == d['loan_end']), None)
        if paper and paper['day'] < game.day:
            return dict(text='借班单还在生效。想让人今天留在原岗，要在这次点名前撤单。',
                        source=paper['id'], label='看原排班')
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
        first_lamp = lamp is d['workshop'][0]
        needed = any(w in job for w in ('灯','照明'))
        if not last_use and ((first_lamp and age == 1) or needed):
            if age == 1:
                text = f"{lamp['makers']}昨晚试亮了一盏手灯，已签名挂在工具间。"
            else:
                text = f"{lamp['makers']}的手灯已挂架{age}天，签条上还没有取用记录。"
            return dict(text=text, source=lamp['source'], object='lamp-rack', slip=lamp['source'], label='看灯架签条')
    return None
