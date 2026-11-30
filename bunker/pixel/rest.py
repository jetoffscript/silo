"""Municipal relief pairs one available worker with one resident's actual shift."""
from bunker.pixel.society import ON_DUTY, record_covered_shift
from bunker.pixel.waterwork import CREW, MIN_ENERGY
from bunker.simulation.world import ROSTER


def roster(game):
    d = game.data
    due = {v['to'] for v in d['pledges'] if v['due'] == game.day and v['kind'] == 'rest'}
    owed = [n for n,p in game.people.items() if (p['debt'] or n in due) and n not in d['rested']]
    owed.sort(key=lambda n: (n in due, game.people[n]['debt'], -game.people[n]['energy']), reverse=True)
    available = {n for n in CREW if game.people[n]['energy'] >= MIN_ENERGY
                 and game.people[n]['shift'] not in (*ON_DUTY, '补休')}
    assignments, used, missed = [], set(), []
    for name in owed:
        if name in used:
            missed.append(name)
            continue
        preferred = reversed(CREW) if ROSTER[name]['部门'] == '农场' else CREW
        helper = next((h for h in preferred if h in available and h not in used and h != name), None)
        if helper is None:
            missed.append(name)
            continue
        assignments.append((name,helper))
        used.update((name,helper))
    return assignments, missed


def label(game):
    pairs, waiting = roster(game)
    if pairs:
        return '兑现补休 · ' + '、'.join(f'{h}替{n}' for n,h in pairs)
    if waiting:
        return '兑现补休 · ' + '、'.join(waiting) + '待替，现无人能接'
    return '兑现补休 · 当前无人欠休或约在今天还休'


def dispatch(game):
    if game.data['support'] != 'rest':
        return
    pairs, waiting = roster(game)
    done = []
    for name, helper in pairs:
        proof = game._cover(name,helper)
        agreement = next((r for r in game.data['relief'] if r.get('kind') != 'filter'
                          and r['status'] == 'signed' and r['due'] == game.day
                          and r['requester'] == name and r['helper'] == helper), None)
        if agreement:
            record_covered_shift(agreement, proof)
        done.append(dict(name=name,helper=helper,place=proof['place'],source=proof['id']))
    if done:
        text = '晚班还休簿：' + '；'.join(f"{a['helper']}已到{a['place']}替{a['name']}签班" for a in done) + '。'
    elif waiting:
        text = '晚班还休簿：现有替班员的岗位或精力不允许接下这班。'
    else:
        text = '晚班还休簿：今天无人待还休，两名替班员各照原班。'
    if waiting:
        text += '市政派出的替班员未接：' + '、'.join(waiting) + '。'
    receipt = game._letter('市政排班室','市长',text,'rest_report')
    receipt.update(socialAction='municipal_relief', assignments=done)
    if done:
        receipt['because'] = done[0]['source']
    game.data['support_used'] = bool(done)
