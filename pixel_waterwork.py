"""The formal canal crew opens the bypass together; one rested worker can clear one screen."""
CREW = ('苏牧', '许澄')
MIN_ENERGY = 40
FULL_COST = 22
SCREEN_COST = 8
CANAL = '中层水渠'


def crew_plan(game):
    available, unavailable = [], []
    for name in CREW:
        p = game.people[name]
        if p['shift'] and p['shift'] != '原岗':
            unavailable.append(name + '正' + p['shift'])
        elif p['energy'] < MIN_ENERGY:
            unavailable.append(f"{name}精力{p['energy']}，不足{MIN_ENERGY}")
        else:
            available.append(name)
    cost = FULL_COST if len(available) == 2 else SCREEN_COST if available else 0
    added = (0, 1, 3)[len(available)]
    return available, unavailable, cost, added


def order_label(game):
    available, unavailable, cost, _ = crew_plan(game)
    if len(available) == 2:
        return f'清渠 · 苏牧、许澄合开旁通引3格，各耗{cost}精力'
    reason = '、'.join(unavailable)
    if available:
        return f"清渠 · {available[0]}单人清滤引1格，耗{cost}精力（{reason}）"
    return f'清渠 · 预计补0格（{reason}）'


def has_formal_crew(game, include_finished=False):
    if game.data['support'] != 'water':
        return False
    if not game.data['support_used']:
        return bool(crew_plan(game)[0])
    if include_finished:
        for e in reversed(game.data['log']):
            if e['day'] < game.day:
                break
            if e.get('socialAction') == 'formal_water':
                return bool(e['crew'])
        # Earlier saves granted the full bypass flow whenever the shift was marked used.
        return True
    return False


def work(game):
    """Return inflow for the caller's meter reading. Only actual on-site workers pay."""
    crew, absent, cost, added = crew_plan(game)
    if crew and any(
        r.get('kind') == 'filter'
        and r['due'] == game.day
        and r['status'] == 'done'
        and r.get('startHour', 18) + 1 == game.hour
        for r in game.data['relief']
    ):
        crew, absent, cost, added = [], ['这一班的渠口已经由短班复测'], 0, 0
    work_ids = {}
    order = next(
        (e for e in reversed(game.data['log']) if e['day'] == game.day and e.get('supportOrder') == 'water'),
        None,
    )
    # Midday the gatekeeper reaches the valve first. Retain the existing walking order.
    arrival_order = reversed(crew) if game.hour < 18 else iter(crew)
    for name in arrival_order:
        p = game.people[name]
        if len(crew) == 1:
            task = '独自清一面滤网，留旁通闸关闭'
        else:
            task = '提网排淤，和同班一起开旁通' if name == CREW[0] else '守住闸轮，和同班一起开旁通'
        game._move(name, CANAL, task)
        before = p['energy']
        p['energy'] -= cost
        if game.hour >= 18:
            p['shift'] = '清渠'
        entry = game._action(name, f"在渠口{task}。精力从{before}降到{p['energy']}。", 'clean')
        if order:
            entry['because'] = order['id']
        work_ids[name] = entry['id']
    if crew:
        summary = ('两人协力开旁通' if len(crew) == 2 else '一人清了单面滤网') + f'，本班引水{added}格。'
        report = game._letter(crew[-1], '市长', summary + '。'.join(absent), 'water_dispatch')
    else:
        report = game._letter('市政排班室', '市长', '、'.join(absent) + '。本班无人接渠，未补水。', 'water_dispatch')
    report.update(socialAction='formal_water', crew=crew, added=added, costEach=cost, work=work_ids)
    if work_ids:
        report['because'] = work_ids[crew[-1]]
    elif order:
        report['because'] = order['id']
    game.data['support_used'] = True
    return added
