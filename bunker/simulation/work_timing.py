"""居民答复工作请求前，用本人能查到的记录估算最早签字时间。"""
from bunker.simulation.kit_desk import MINUTES
from bunker.simulation.night import DESK
from bunker.simulation.pump_round import WORK, travel_time

ON_TIME, LATE, UNKNOWN = "可按时", "来不及", "待核实"
CONDITIONAL = "有条件愿意帮忙"
TAKEN = "已签或已由他人承办"


def availability(game, name):
    pump = game.pump
    place = game.world.people[name].location
    if name in pump.travel:
        return "正在赶路", pump.travel[name], pump.spec.site
    for point, (worker, start) in pump.active.items():
        if worker == name:
            return point, start + WORK, place
    kit = pump.kit
    if kit and kit.worker == name and not kit.signed:
        return kit.material + "交接单", kit.start + MINUTES, place
    return "没有连续占岗工序", game.minutes, place


def ticket_estimate(game, name, owner, result, next_tick, free):
    watch, desk = game.ticket_watch, game.desk_shift
    result["说明"] = "联班单没有固定收单期限，须确认现场签领情况。"
    if watch.finished.get(owner) == name or (result["本人位置"] == DESK and owner in watch.finished):
        result.update(判断=TAKEN, 说明="我看到的记录显示这张单已经签字。")
        return result
    if result["本人位置"] != DESK or not watch.remaining(game) or name not in game.term.crew:
        return result
    if owner not in desk.posted():
        result["说明"] = "现场没有这张单。"
        return result
    holder = watch.owners(desk).get(owner)
    if holder and holder != name:
        result.update(判断=TAKEN, 说明="现场簿册已有签领记录。")
        return result
    if watch.active_ticket(desk, name) not in (None, owner):
        result["说明"] = "要先办结本人已领的联班单。"
        return result
    # Contact runs before this minute's ticket turn. A mayoral letter arrives between ticks.
    turns = 1 if owner in watch.in_progress(desk) else 2 if holder else 3
    wait = int(next_tick) + watch.elapsed % 2
    # Round any remaining continuous duty up to this resident's next legal ticket turn.
    if game.minutes + wait < free:
        wait += 2 * ((free - game.minutes - wait + 1) // 2)
    result.update(路程分钟=0, 最早签完=game.clock(wait + 2 * (turns - 1)),
                  说明=f"还需{turns}轮办理，每两分钟一轮，没有固定收单期限。", 判断=ON_TIME)
    return result


def estimate(game, name, item, *, next_tick=False):
    pump, now = game.pump, game.minutes
    spec, kit = pump.spec, pump.kit
    here = game.world.people[name].location
    current, free, origin = availability(game, name)

    def stamp(minute):
        return game.clock(minute - now) if minute is not None else None

    point = item in spec.points
    destination = spec.site if point else DESK
    result = {"本人位置": here, "正在做": current, "最早脱身": stamp(free), "目的地": destination,
              "路程分钟": None, "连续工时": None, "最早签完": None, "截止": None, "判断": UNKNOWN}
    if item.endswith("的联班单"):
        return ticket_estimate(game, name, item.removesuffix("的联班单"), result, next_tick, free)
    if not point and item != spec.material + "交接单":
        return result

    work = WORK if point else MINUTES
    if origin == destination:
        route = 0
    elif point:
        route = travel_time(origin, spec)
    elif origin == spec.site:
        route = travel_time(DESK, spec)
        result["路程依据"] = "按交接台到巡检点的同一路段折返估算，未预订返程。"
    else:
        route = None
    deadline = None
    if point and pump.opened >= 0 and (name in pump.ready or here == spec.site):
        deadline = pump.deadline
    if not point and kit and (here == DESK or name in kit.readers or kit.worker == name):
        deadline = kit.due
    finish = None
    if current == item:
        finish = free
    elif route is not None:
        free_to_move = max(free, now + int(next_tick))
        ready = pump.ready.get(name, now)
        finish = (max(free_to_move, ready) + route if point else max(free_to_move + route, ready)) + work
    result.update(路程分钟=route, 连续工时=work, 截止=stamp(deadline))
    if point:
        visible = here == spec.site
        note = pump.notices.get(name, {})
        taken = (item in note.get("done", ()) or pump.done.get(item, [None])[0] == name
                 or visible and (item in pump.done or item in pump.active and pump.active[item][0] != name))
    else:
        taken = kit and (here == DESK or kit.worker == name) and kit.worker and (kit.signed or kit.worker != name)
    if taken:
        result.update(判断=TAKEN, 说明="已知该项已签或已有承办人。", 最早签完=None)
    elif finish is not None and deadline is not None and finish > deadline:
        result.update(判断=LATE, 理论最早签完=stamp(finish))
    elif name in pump.ready and finish is not None and deadline is not None and (current == item or here == destination):
        result.update(判断=ON_TIME, 最早签完=stamp(finish))
    else:
        result["说明"] = "仍需核实办理资格、路线或现场单据。"
        if name in pump.ready and finish is not None:
            result["理论最早签完"] = stamp(finish)
    return result


def departure_budget(game, name):
    """交接台上可开工也可出发时，比较本人眼下两条路。返程只算物理下界。"""
    pump = game.pump
    spec, kit = pump.spec, pump.kit
    now = game.minutes
    stay = estimate(game, name, spec.material + "交接单")
    distance = travel_time(DESK, spec)
    arrival = now + distance
    notice = pump.notices.get(name, {})
    assigned = notice.get("assignment")
    points = {}
    for point in spec.points:
        if point in notice.get("done", ()):
            points[point] = "通报已签。"
        elif assigned and assigned["point"] == point:
            expected = assigned["start"] + WORK
            relation = "晚于" if arrival > expected else "等于" if arrival == expected else "早于"
            points[point] = (f"通报称{assigned['worker']}接手，预计{game.clock(expected - now)}签。"
                             f"本人抵达{relation}预计签字时间；只有到场仍待办才有活可接。")
        else:
            points[point] = f"现况待核实。若抵达时仍可领，最早{game.clock(distance + WORK)}签这一项。"

    # No return action is reserved. Even turning around at arrival costs the outward journey again.
    round_trip = 2 * distance
    finish = now + round_trip + stay["连续工时"]
    return {
        "留台": {"事项": spec.material + "交接单", "连续工时": stay["连续工时"],
               "最早签完": stay["最早签完"], "收单": stay["截止"]},
        "去巡检": {"地点": spec.site, "路程分钟": distance, "抵达": game.clock(distance), "各项": points},
        "即到即返": {"假设": "到场不做巡检，立即按原路返回；返程尚未安排。",
                  "最早回台": game.clock(round_trip), "理论最早签完": game.clock(finish - now),
                  "超过收单分钟": max(0, finish - kit.due)},
    }
