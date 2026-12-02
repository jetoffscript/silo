"""Timed personal errands between scheduled shifts in the twelve-day term."""
from bunker.pixel import walk
from bunker.pixel.society import WISHES, ON_DUTY, departure_views
from bunker.pixel.space import arrive, route, encounters, layout


def reconsider(game, name, minute):
    """An urgent reading can replace a personal errand if both legs still fit."""
    p = game.people[name]
    trip = p.get('breakTrip')
    plan = p.get('walkNews', {}).get('pending')
    if not trip or trip.get('archiveSource') or trip.get('resume') or not plan or plan['kind'] != 'water' or plan['value'] > 2:
        return
    if plan['due'] != game.day or p['trust'].get(plan['sender'], 48) + p['concern'] < 84:
        return
    position = p['route'][-1]
    occupied = [q['route'][-1] for n, q in game.people.items() if n != name]
    dest = arrive(name, plan['site'], occupied, game.data['mapVersion'])
    detour = route(position, dest, game.data['mapVersion'])[1:]
    back = route(dest, trip['steps'][-1], game.data['mapVersion'])[1:]
    if not detour or not back or minute + len(detour) + len(back) + 4 >= game._next_node()[1] * 60:
        return
    original = dict(site=trip['site'], purpose=trip['purpose'], steps=back, wait=1)
    trip.update(site=plan['site'], purpose='亲自复核水位', steps=detour, resume=original)
    game._event('decision', name, '', f"推迟{original['purpose']}，先去核对水位。", because=plan['source'],
                prior=original['purpose'], chosen=trip['purpose'], private=True)


def advance(game, until):
    start = game.minute
    people = game.people
    for p in people.values():
        p['route'] = [p['route'][-1]]
    views = None
    for minute in range(start + 1, until + 1):
        game.data['hour'], game.data['minuteOfHour'] = divmod(minute, 60)
        moving = {}
        for name, p in people.items():
            trip = p.get('breakTrip')
            if not trip:
                if (minute % 15 != 1 or not 12 <= game.hour < 14 or p.get('breakDay') == game.day
                        or p['shift'] in ON_DUTY or name in game.data['site_crew'] or p['energy'] < 45
                        or game._roll(name, f'午休去处/{minute}') >= 22):
                    continue
                _, site, _, purpose = WISHES[p['wish']]
                if site == p['place']:
                    continue
                others = [q['route'][-1] for n,q in people.items() if n != name]
                dest = arrive(name, site, others, game.data['mapVersion'])
                steps = route(p['route'][-1], dest, game.data['mapVersion'])[1:]
                _, next_hour = game._next_node()
                if not steps or minute + len(steps) + 3 >= next_hour * 60:
                    continue
                trip = p['breakTrip'] = dict(site=site, steps=steps, wait=0, purpose=purpose)
                p['breakDay'] = game.day
                game._action(name, '趁午休' + purpose, 'break_depart')
            if trip['wait']:
                trip['wait'] -= 1
                continue
            before = p['route'][-1]
            after = trip['steps'].pop(0)
            moving[name] = [before, after]
            p['route'].append(after)
            p['activity'] = '在去' + trip['site'] + '的路上'
            p['place'] = f"{('下层','中层','上层')[after['floor']-1]}过道"
            if not trip['steps']:
                p.update(place=trip['site'], activity=trip['purpose'])
                if 'archiveSource' in trip:
                    game._event('action', name, name, '走到了' + trip['site'] + '。', private=True,
                                archiveAct='arrive', because=trip['archiveSource'], place=trip['site'])
                else:
                    game._action(name, '到了' + trip['site'] + '，' + trip['purpose'], 'break_arrive')
                if 'resume' in trip:
                    plan = p['walkNews'].pop('pending')
                    observed = game.data['water']
                    result = game._action(name, f'亲自复核水位为{observed}格，继续原来的行程。', 'walk_checked')
                    result.update(walkAction='checked', newsKind='water', observed=observed,
                                  changed=observed != plan['value'], because=plan['source'])
                    p['walkNews'].setdefault('checked', {})['water'] = game.day
                    if result['changed']:
                        game._letter(name, plan['sender'], result['text'], 'walk_correction', because=result['id'])
                    p['breakTrip'] = trip['resume']
                else:
                    del p['breakTrip']
        if not moving:
            continue
        paths = {n: moving.get(n, [p['route'][-1]]) for n,p in people.items()}
        for a,b,tick,point in encounters(paths):
            if views is None:
                views = departure_views(people)
                walk.prepare(game, views)
            if walk.exchange(game, (a,b), views, game.time, tick, point, layout(game.data['mapVersion']), paths=paths):
                for n in (a,b):
                    if trip := people[n].get('breakTrip'):
                        reconsider(game, n, minute)
                        trip['wait'] = 2
                views = None
