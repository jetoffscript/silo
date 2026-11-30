"""从本人可读的工单、私信和签字簿生成分工记录，不改变世界状态。"""
import json
import re

from bunker.simulation.desk_shift import HOME
from bunker.simulation.night import DESK
from bunker.simulation.work_timing import CONDITIONAL, LATE, ON_TIME, TAKEN, estimate


def direct_request(text, items):
    """只认直接向收件人提出、对象唯一的工作请求。转述及含糊的原文仍保留在收件箱。"""
    requests = []
    for clause in re.split(r"[。！？!?；;\n]", text):
        clause = clause.strip()
        if not re.match(r"^(?:你(?:能|可以|可否|愿意|方便)|能否|可否|请(?:你|帮我|(?=留|在|核对|复核|签|承办|接手|办理|登记|检查|测量|抄录))|麻烦你|方便)", clause):
            continue
        if re.search(r"[“「『]|(?:告诉|转告|转问|让|转述|代问|谁|是否|如果|不要|不必|不用|别|先不|暂缓)", clause):
            continue
        matches = [item for item in items if item in clause]
        if len(matches) == 1 and re.search(r"核对|复核|签|承办|接手|办理|登记|检查|测量|抄录", clause):
            requests.append((matches[0], clause))
    return requests[0] if len(requests) == 1 else None


def work_account(game, name, focus=None):
    pump = game.pump
    location = game.world.people[name].location
    slip = pump.spec.material + "交接单"
    titles = [*pump.spec.points, slip, *(n + "的联班单" for n in game.world.people)]
    desk = game.desk_shift
    watch = game.ticket_watch
    claims = watch.owners(desk)
    started = watch.in_progress(desk)
    receipts = []
    signed = []

    def add(item, actor, status, source):
        receipts.append(dict(事项=item, 经办人=actor, 状态=status, 依据=source))
        if actor == name and status == "已签字":
            signed.append(item)

    for point, (actor, _) in pump.active.items():
        if actor == name or location == pump.spec.site:
            add(point, actor, "已接手", "巡检簿")
    for point, (actor, _) in pump.done.items():
        if actor == name or location == pump.spec.site:
            add(point, actor, "已签字", "巡检簿")
    notice = pump.notices.get(name, {})
    assignment = notice.get("assignment")
    if assignment and location != pump.spec.site:
        add(assignment["point"], assignment["worker"], "通报时已接手", "本人收到的巡检通报")
    kit = pump.kit
    if kit and (kit.worker == name or location == DESK):
        add(slip, kit.worker or "无人", "已签字" if kit.signed else ("已接手" if kit.worker else "尚未签领"), "交接台工单")
    for owner, actor in claims.items():
        if actor == name or location == DESK:
            title = owner + "的联班单"
            status = "已签领"
            if owner in started:
                status = "已开工"
            if watch.finished.get(owner) == actor:
                status = "已签字"
            add(title, actor, status, "第三班交接簿")

    if desk.working.get(name) == HOME or name in watch.home_work:
        add("第三班原岗值班", name, "已登记开工", "本人岗位记录")

    requests = []
    mentions = []
    person = game.world.people[name]
    received = [(m["id"], m["sender"], m["text"]) for m in game.contact.local(name) if m["recipient"] == name]
    for i, note in enumerate(person.observations):
        sender, mark, text = note.partition("给我的私信：")
        if mark and sender in game.world.people:
            received.append((f"业务-{i}", sender, text))
    for i, msg in enumerate(game.history[name]):
        if msg["role"] == "user":
            received.append((f"市长-{i}", "市长", msg["content"]))
    for mid, sender, text in received:
        # Quoted personal mail is evidence of what the sender said, never of a signature.
        for clause in re.split(r"[。！？!?；;\n]", text):
            if "我" in clause and any(t in clause for t in titles) and re.search(r"接手|接了|负责|签完|已完成", clause):
                mentions.append({"发件人": sender, "原话": clause.strip()})
        request = direct_request(text, titles)
        if request:
            item, quote = request
            requests.append(dict(信号=mid, 发件人=sender, 被请求人=name, 事项=item, 请求原话=quote,
                                 发件人原文=text))
    travel = [note for note in person.observations
              if note.startswith(f"抵达{pump.spec.short}巡检台。")
              or (note.startswith("我从") and note.endswith(f"出发去{pump.spec.short}巡检。"))]
    # Sources have separate clocks. Preserve recent requests from each, plus the focused reply.
    def channel(r):
        key = r["信号"]
        return "自主" if isinstance(key, int) else key.split("-")[0]
    recent = [r for source in ("自主", "业务", "市长")
              for r in [q for q in requests if channel(q) == source][-3:]]
    if focus and all(r["信号"] != focus for r in recent):
        recent.extend(r for r in requests if r["信号"] == focus)
    if game.reply_timing and focus:
        for request in recent:
            if request["信号"] == focus:
                request["履约测算"] = estimate(game, name, request["事项"], next_tick=request["发件人"] == "市长")
    if not receipts and not recent and not travel and not mentions:
        return {}
    return {"本人": name, "本人位置": location, "可见的工作记录": receipts,
            "来信中的自述": mentions[-3:], "收到的分工请求": recent, "本人实际行程": travel[-2:], "本人已签": signed}


def with_account(game, name, messages, *, focus=None, conversation=False):
    if not game.work_accounts:
        return messages
    account = work_account(game, name, focus)
    if not account:
        return messages
    kit = game.pump.kit
    if kit and focus and any(q["事项"] == kit.material + "交接单" and q.get("履约测算", {}).get("截止")
                             for q in account["收到的分工请求"]):
        kit.remember_due(game, name)
    messages = [dict(m) for m in messages]
    if not messages:
        return [{"role": "user", "content": json.dumps({"我的分工记录": account}, ensure_ascii=False)}]
    if conversation:
        messages[0]["content"] += "\n我的分工记录：" + json.dumps(account, ensure_ascii=False)
    else:
        try:
            view = json.loads(messages[-1]["content"])
        except (TypeError, ValueError):
            view = None
        if not isinstance(view, dict):
            messages.append({"role": "user", "content": json.dumps({"我的分工记录": account}, ensure_ascii=False)})
            return messages
        view["我的分工记录"] = account
        messages[-1]["content"] = json.dumps(view, ensure_ascii=False)
    return messages


STANCES = ("愿意承办", "婉拒承办", "暂不承诺")


def reply_stances(request):
    timing = request.get("履约测算")
    if not timing or timing["判断"] == ON_TIME:
        return STANCES
    if timing["判断"] == TAKEN:
        return ("说明办理记录", "婉拒承办", "暂不承诺")
    return (CONDITIONAL, "婉拒承办", "暂不承诺")


def timing_summary(timing):
    def clock(key):
        return timing[key].rsplit(" ", 1)[-1]

    parts = [f"最早{clock('最早脱身')}能放下手头的活"]
    if timing.get("路程依据"):
        parts.append(f"即使能按原路折返也要{timing['路程分钟']}分钟")
    elif timing["路程分钟"] is not None:
        parts.append(f"路程按{timing['路程分钟']}分钟算" if timing["路程分钟"] else "届时无需再赶路")
    if timing["最早签完"]:
        parts.append(f"最早{clock('最早签完')}签完")
    elif timing.get("理论最早签完"):
        parts.append(f"单算路程和工时也要到{clock('理论最早签完')}")
    if timing["截止"]:
        parts.append(f"{clock('截止')}截止")
    if timing["判断"] == LATE:
        parts.append("赶不上原期限")
    elif timing["判断"] != ON_TIME:
        parts.append(timing.get("说明", "能否按期承办还需核实").rstrip("。"))
    return "，".join(parts) + "。"


def receipt_reply(account, request, stance, original):
    """态度由本人选。正文中涉及谁做了什么的部分只能引用这封信和本人可读的簿册。"""
    item = request["事项"]
    facts = [f"我在{account['本人位置']}。"]
    for entry in account["可见的工作记录"]:
        task, actor, status = entry["事项"], entry["经办人"], entry["状态"]
        if task in original and status in ("已签字", "已接手", "通报时已接手"):
            facts.append(f"我看到的记录是「{task}」由{actor}{'签字' if status == '已签字' else '接手'}。")
    facts.append(f"你托我办的是「{item}」。")
    if item in account["本人已签"]:
        facts.append("我已签字。")
    else:
        facts.append("我还没签字。")
    timing = request.get("履约测算")
    if timing:
        facts.append(timing_summary(timing))
    conditional = ("如果能改期并确认可以开工，我愿意帮忙。" if timing and timing["判断"] == LATE
                   else "等办理条件确认，我愿意帮忙。")
    facts.append({CONDITIONAL: conditional, "说明办理记录": "请以现有签领记录为准。", "愿意承办": "我愿意承办。", "婉拒承办": "这项我不能接。", "暂不承诺": "我暂时不能答应。"}[stance])
    return "".join(facts)
