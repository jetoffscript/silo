"""Private counteroffers for a one-hour shift cleaning a real irrigation filter."""
from bunker.simulation.world import ROSTER
from bunker.pixel.waterwork import has_formal_crew


def request_filter_shift(game, witnesses):
    d = game.data
    if d['water'] > 2 or (d['damage'] and d['damage']['active']):
        return
    for n in witnesses:
        measurement = next(
            m for m in reversed(game.people[n]['memory']) if m['tag'] == 'dry' and m['day'] == game.day
        )
        game._remember(n, 'filter_witness', f"我在渠边亲自读到{d['water']}格。", measurement['source'])
    readings = [
        n
        for n in witnesses
        if any(m['tag'] == 'filter_witness' and m['day'] == game.day - 1 for m in game.people[n]['memory'])
    ]
    recent = [r for r in d['relief'] if r.get('kind') == 'filter' and game.day - r['due'] <= 2]
    if recent:
        last = recent[-1]
        if d['water'] <= 1 and game.day > last['due'] and last['status'] != 'done':
            present = next((n for n in readings if n == last['requester']), None)
            if present:
                post = game._post(present, f"我先前提交的一人清滤尚未办成，今天复测只有{d['water']}格。请两层带当班签收页来核。", 'water_case')
            else:
                return
            text = f"第{last['due']}天提出的一人清滤未成行。今日渠边复测只剩{d['water']}格，请两层凭签收页议班。"
            for n in readings:
                if n != present:
                    e = game._talk(present, n, text, 'water_warning')
                    source = e['id']
                else:
                    source = post['id']
                detail = '我拿自己先前签的单对过。' if n == present else f'我与{present}当面核过先前的单。'
                game._remember(n, 'unresolved_water', f"在渠边复测{d['water']}格。" + detail, source)
            recipient = '陈冬'
            warning = game._letter(present, recipient, text, 'unresolved_water')
            # 签字原测记录只有本来做书面交接的人会附上，其他人只送一次口述的申诉。
            if '书面' in game.people[present]['priority']:
                note = next(m for m in reversed(game.people[present]['memory']) if m['tag'] == 'filter_witness')
                game._letter(
                    present,
                    recipient,
                    f"随信附签名原始读数，{note['text']}记录号{note['source']}；申请回签号{last['reply']}。",
                    'attached_reading',
                )['because'] = note['source']
            warning['because'] = post['id']
        if game.day - recent[-1]['due'] < 2:
            return
    if not readings or has_formal_crew(game, include_finished=True):
        return
    # 源于本人的通讯与关系。先征询再答应；执行时仍要复核正式排班与体力。
    for n in sorted(readings, key=lambda x: game._roll(x, '清滤提议')):
        p = game.people[n]
        roster = sorted(
            (
                k
                for k in set(p['trust']) | set(p['contacts'])
                if k in game.people
                and k not in witnesses
                and ROSTER[k]['岗位'] not in ('农场替班员',)
                and ROSTER[k]['部门'] == '农场'
            ),
            key=lambda k: (-p['trust'].get(k, 48), game._roll(k, '清滤帮手')),
        )
        if not roster:
            continue
        h = roster[0]
        ask = game._letter(n, h, '我的巡水簿连续两天压红线。愿不愿17时放下自己的收尾活，来渠口跟我对单、临时清一道滤网？', 'filter_ask')
        worker = game.people[h]
        if worker['debt'] or worker['assignment'] or worker['energy'] < 45 or worker['plan']:
            game._letter(h, n, '我的班或私人约定已经排满，今晚不能签这一小时。', 'declined')
            return
        ack = game._letter(h, n, f'我可以在17时到渠口跟你交单，清一道滤网。要占用我本岗的一小时，等市长签字。', 'filter_signed')
        ack['because'] = ask['id']
        text = f'我在渠边连续两次亲自读到红线。{h}回签愿意17时到渠口接单，少做一小时本岗收尾；18时复测，预计补一格水；两名正式替班员仍可另用。'
        proposal = game._letter(n, '市长', text, 'proposal')
        proposal['because'] = ack['id']
        d['relief'].append(
            dict(
                kind='filter',
                startHour=17,
                requester=n,
                helper=h,
                due=game.day,
                status='offered',
                reply=ack['id'],
                proposal=proposal['id'],
                decision='pending',
                proposal_text=text,
            )
        )
        return


def approved_filters(game):
    return (r for r in game.data['relief'] if r.get('kind') == 'filter' and
            r['due'] == game.day and r['decision'] == 'approved')


def shift_hours(game):
    hours = set()
    for r in approved_filters(game):
        start = r.get('startHour', 18)
        if r['status'] == 'offered':
            hours.add(start)
        elif r['status'] == 'working':
            hours.add(start + 1)
    return hours


def start_filter_shift(game):
    for r in approved_filters(game):
        if r['status'] != 'offered' or game.hour != r.get('startHour', 18):
            continue
        n, h = r['requester'], r['helper']
        assigned = any(game.people[x]['shift'] or game.people[x]['assignment'] == 'extend'
                       or (game.hour < 18 and x in game.data['site_crew']) for x in (n, h))
        nominated = game.data['resolution'] and ({n, h} & set(game.data['resolution']['roster'].values()))
        formal = has_formal_crew(game)
        if formal or assigned or nominated or game.people[h]['energy'] < 40:
            reason = '同一道滤网刚发给市政清渠班，我保留原岗。' if formal else '清滤没交成单，有人另在值班或体力不足。'
            notice = game._letter(h, '市长', reason + '本次短班没有另外补水。', 'filter_failed')
            notice['because'] = r['proposal']
            r.update(status='failed', proof=notice['id'])
            continue
        for who, role in ((n, '复测'), (h, '清渠')):
            game._move(who, '中层水渠', '查验巡水单，留下复测' if who == n else '接下一小时清滤，在渠口开工')
            game.people[who]['shift'] = role
        hand = game._talk(n, h, '把巡水单交给你，按标线疏一道滤网，我在这边看水表。', 'filter_handover')
        hand['because'] = r['proposal']
        r.update(status='working', handover=hand['id'])


def finish_filter_shift(game):
    for r in approved_filters(game):
        if r['status'] != 'working' or game.hour != r.get('startHour', 18) + 1:
            continue
        n, h = r['requester'], r['helper']
        # Last-minute formal reassignment takes precedence at the same inlet.
        formal = has_formal_crew(game)
        present = all(game.people[who]['place'] == '中层水渠' for who in (n,h))
        for who, shift in ((n,'复测'),(h,'清渠')):
            if game.people[who]['shift'] == shift:
                game.people[who]['shift'] = ''
        if formal or not present:
            reason = '正式清渠班接过了同一道滤网' if formal else '有人离开渠口，没能一起复测'
            notice = game._letter(h, '市长', f'{reason}，这张短班单没有另记水量。', 'filter_failed')
            notice['because'] = r['handover']
            r.update(status='failed', proof=notice['id'])
            continue
        game.people[h]['energy'] -= 8
        before = game.data['water']
        game.data['water'] = min(6, before + 1)
        proof = game._action(h, f"完成一小时清滤，蓄水从{before}格升到{game.data['water']}格。本岗收尾少做一小时。", 'filter_done')
        proof.update(because=r['handover'], socialAction='filtered')
        r.update(status='done', proof=proof['id'])
        game._letter(n, '市长', proof['text'], 'filter_receipt').update(because=proof['id'], meter=game.data['water'])
