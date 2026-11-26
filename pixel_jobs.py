"""The repair bench keeps each batch on the day it was received, until somebody signs it off."""


def initialize(data):
    if 'repairQueue' not in data and data['mapVersion'] >= 3:
        data['repairQueue'] = []
        if data['backlog']:
            data['repairQueue'].append(dict(job=None, day=None, source=None, count=data['backlog']))


def received(game, job, count, receipt):
    queue = game.data.get('repairQueue')
    if queue is not None and count:
        queue.append(dict(job=job, count=count, day=game.day, source=receipt['id']))


def is_electric(job):
    return job and any(word in job for word in ('灯','照明'))


def matching(game, electric):
    return next((lot for lot in game.data['repairQueue']
                 if lot['job'] and not lot.get('machine') and bool(is_electric(lot['job'])) == electric), None)


def next_lot(game):
    queue = game.data.get('repairQueue', [])
    preferred = (game.data.get('workPriority') or {}).get('source')
    return next((lot for lot in queue if preferred and lot['source'] == preferred), queue[0] if queue else None)


def settle(game, count, *, source=None):
    """FIFO for the regular crew; a named batch for a specialist with the right instrument."""
    records = []
    queue = game.data['repairQueue']
    for lot in list(queue):
        if count <= 0:
            break
        if source is not None and lot['source'] != source:
            continue
        take = min(count, lot['count'])
        records.append(dict(lot, count=take))
        count -= take
        lot['count'] -= take
        if not lot['count']:
            queue.remove(lot)
    game.data['backlog'] = sum(lot['count'] for lot in queue)
    return records


def older_receipt(records, today):
    old = [r for r in records if r['day'] != today]
    if not old:
        return ''
    pieces = []
    for r in old:
        title = f"第{r['day']}天的{r['job']}" if r['job'] else '接手时未分项的工单'
        pieces.append(title + f"（{r['count']}件）")
    return '其中接着办完了' + '、'.join(pieces) + '。'



def priority(game):
    queue = game.data.get('repairQueue', [])
    chosen = (game.data.get('workPriority') or {}).get('source')
    eligible = [r['source'] for r in queue if r['source']] if (
        len(queue) > 1 and game.hour < 9 and not game.data['outcome']
    ) else []
    return dict(eligible=eligible, chosen=chosen)


def pin(game, source):
    options = priority(game)
    if source not in options['eligible'] or source == options['chosen']:
        raise ValueError('只能在早班点名前改签仍在架的一批工件。')
    lot = next(r for r in game.data['repairQueue'] if r['source'] == source)
    receipt = game._event('report', '市长', '检修台',
                          f"我把{lot['job']}的工签移到最前。工时和到场人数照常点名。",
                          because=source, workPriority=source, public=True)
    game.data['workPriority'] = dict(source=source, order=receipt['id'])
