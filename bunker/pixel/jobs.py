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
    for_day = game.day + int(game.hour >= 9)
    field = "nextPriority" if for_day > game.day else "workPriority"
    instruction = game.data.get(field) or {}
    eligible = [r["source"] for r in queue if r["source"]] if (
        len(queue) > 1 and for_day <= game.term_days and not game.data["outcome"]
    ) else []
    return dict(eligible=eligible, chosen=instruction.get("source"), order=instruction.get("order"), forDay=for_day)


def pin(game, source, for_day=None):
    options = priority(game)
    if for_day is None:
        for_day = game.day
    if type(for_day) is not int or for_day != options["forDay"]:
        raise ValueError("这张优先单的点名日期与当前班次不合。")
    if source not in options["eligible"] or source == options["chosen"]:
        raise ValueError("请在仍待排工的批次里另选一张工签。")
    lot = next(r for r in game.data["repairQueue"] if r["source"] == source)
    later = for_day > game.day
    when = f"第{for_day}天点名时" if later else "本班点名前"
    receipt = game._event("report", "市长", "检修台",
                          f"{when}先办{lot['job']}。工时和到场人数照常点名。",
                          because=source, workPriority=source, public=True, forDay=for_day)
    field = "nextPriority" if later else "workPriority"
    game.data[field] = dict(source=source, order=receipt["id"])


def start_shift(game):
    game.data.pop("workPriority", None)
    instruction = game.data.pop("nextPriority", None)
    if not instruction:
        return
    if any(lot["source"] == instruction["source"] for lot in game.data.get("repairQueue", [])):
        game.data["workPriority"] = instruction
        return
    order = game.data["log"][int(instruction["order"][1:])-1]
    game._event("report", "检修台", "市长", f"昨天的优先单已经销单。原批次已办完，今早按架上余单排班。原指令：{order['text']}",
                because=order["id"], priorityStatus="cleared")
