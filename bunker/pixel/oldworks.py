"""Two worn machines, their actual load and the signed work tickets that restore them.

A gate loses water until the bench replaces its return spring. A lathe with
a sticking feed screw can do one manual job. Workers can use the power feed
in the same shift if they repair it with that first hand operation.
"""
from bunker.pixel import jobs as pixel_jobs


MACHINES = {
    'gate': ('尾渠回位阀的弹簧', 6, '巡水时回位阀合不严，每次巡水会多漏一格。'),
    'lathe': ('检修台进给丝杠', 5, '丝杠卡住，只能用手轮先修一件。'),
}


def _file(game, key, witness, inherited=False):
    row = game.data['machineWear'][key]
    title, limit, symptom = MACHINES[key]
    prefix = '接过夜班，我在现场试了一次。' if inherited else f"上次归零后，刻度已经走到{row['load']}/{limit}。"
    if key == 'lathe':
        shift = '今早' if game.hour < 9 else '下一班'
        symptom += f'{shift}若先换丝杠，又有足够借班人手到场，就能接着修下一件。'
    observation = game._action(witness, symptom, 'machine_reading')
    observation.update(wearFaultObserved=key, load=row['load'], limit=limit)
    receipt = game._letter(witness, '市长', f'{prefix}{symptom}我已给{title}挂一张工签。',
                           'machine_fault', because=observation['id'], wearFault=key, load=row['load'], limit=limit,
                           facilityRecord=dict(kind='opening', count=game.data['backlog'] + 1))
    row['source'] = receipt['id']
    game.data['backlog'] += 1
    pixel_jobs.received(game, title, 1, receipt)
    game.data['repairQueue'][-1]['machine'] = key


def inherit(game):
    game.data['machineWear'] = {key: dict(load=limit, source=None)
                                for key, (_, limit, _) in MACHINES.items()}
    game._move('陈冬', '下层检修台', '接夜班试转检修台手轮')
    _file(game, 'lathe', '陈冬', inherited=True)
    game._move('林禾', '中层水渠', '接夜班复查回位阀')
    _file(game, 'gate', '林禾', inherited=True)


def broken(game, key):
    return (game.data.get('machineWear') or {}).get(key, {}).get('source')


def sign_off(game, records):
    for lot in records:
        key = lot.get('machine')
        if key and broken(game,key) == lot['source']:
            game.data['machineWear'][key].update(load=0, source=None)


def load(game, key, amount, witness):
    if not amount or 'machineWear' not in game.data or broken(game, key):
        return
    row = game.data['machineWear'][key]
    row['load'] += amount
    if row['load'] >= MACHINES[key][1]:
        _file(game, key, witness)


def regular_shift(game, capacity):
    queue = game.data['repairQueue']
    before = broken(game, 'lathe')
    done = []
    for _ in range(capacity):
        if not queue:
            break
        lot = pixel_jobs.next_lot(game)
        piece = pixel_jobs.settle(game, 1, source=lot['source'])
        sign_off(game,piece)
        if done and done[-1]['source'] == piece[0]['source']:
            done[-1]['count'] += 1
        else:
            done.extend(piece)
        if broken(game,'lathe'):
            break
    return done, bool(before and broken(game,'lathe') and capacity > len(done) and queue)


def morning_operator(game, crew):
    if crew:
        return crew[0]
    # The ordinary operator has a real morning destination as well as a name.
    workers = ('陈冬', '卢青', '季师傅', '阿岚')
    available = [n for n in workers if not game.people[n]['assignment']]
    name = max(available or workers, key=lambda n: game.people[n]['energy'])
    game._move(name, '下层检修台', '开常班，试车后照工签顺序加工')
    return name
