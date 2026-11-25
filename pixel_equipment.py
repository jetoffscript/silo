"""Tools residents finish together remain physical objects in the same campaign."""

WORKSHOP = '下层工具间'
BENCH = '下层检修台'


def store_finished_lamp(game, pair, repair):
    makers = '和'.join(pair)
    entry = game._action(pair[0], f'把刚和{pair[1]}修亮的手灯挂到工具间公用架，签了两人的名字。', 'shared_tool')
    entry['because'] = repair['id']
    game._remember(pair[1], 'shared_tool', entry['text'], entry['id'])
    game.data['workshop'].append(dict(kind='handlamp', makers=makers, source=entry['id'],
                                      place=WORKSHOP, madeDay=game.day, lastUse=None))


def inspect_with_lamp(game, job, inspector, pending):
    if pending <= 0 or not any(word in job for word in ('应急灯', '照明线')):
        return 0
    person = game.people[inspector]
    if person['energy'] < 32 or inspector in game.data['site_crew']:
        return 0
    # An inspector can check a public rack. Only a signed, physically present
    # lamp can come off it. The next inspector can also use one left at the bench.
    game._move(inspector, WORKSHOP, '到公用工具架核对试灯签条')
    lamps = [lamp for lamp in game.data['workshop'] if lamp['kind'] == 'handlamp']
    if not lamps:
        game._action(inspector, '查看工具间公用架，没找到试亮过的手灯；照常班工时验收。', 'tool_check')
        return 0
    lamp = next((item for item in lamps if item['place'] == BENCH), lamps[0])
    if lamp['lastUse'] and lamp['lastUse']['day'] == game.day:
        return 0
    if lamp['place'] == BENCH:
        slip = game._action(inspector, '查见架签：上一班把手灯留在检修台，去那里找。', 'tool_check')
        slip['because'] = lamp['lastUse']['source']
        game._move(inspector, BENCH, '照架签去检修台找试灯')
    pickup = game._action(inspector, f"从{lamp['place']}取下{lamp['makers']}修好的手灯，看过灯架签条。", 'tool_pickup')
    pickup['because'] = lamp['source']
    game._move(inspector, BENCH, f'拿手灯在检修台验收{job}')
    tested = game._action(inspector, f'接上这盏已试亮的手灯，验出一件{job}的接点故障，修好复测后销单。手灯留在检修台。', 'repair')
    tested['because'] = pickup['id']
    person['energy'] = max(0, person['energy'] - 3)
    if lamp['place'] == WORKSHOP:
        lamp['movedDay'] = game.day
    lamp.update(place=BENCH, lastUse=dict(day=game.day, source=tested['id'], job=job))
    receipt = game._letter(inspector, '市长', f"{lamp['makers']}一起修过的手灯今天派上用场。我用它复测{job}，多销一张工单。灯留在检修台。", 'lamp_test')
    receipt.update(because=tested['id'], tag='lamp_test')
    return 1
