"""Residents revisit their own plans after the hearing, using only local evidence."""
from bunker.pixel.photo_accounts import flags_missing_date, testimony

from bunker.simulation.world import ROSTER
from bunker.pixel.society import ON_DUTY

WORK = "照常值班"
PEER = "向消息来源核实"
MAYOR = "向市长索取说明"


def date_target(g, name, event):
    witnesses = [n for n in event.get("signers", []) if n in g.people and n != name]
    if witnesses:
        return max(witnesses, key=lambda n: g.people[name]["trust"].get(n, 48))
    return event["from"]


def evidence(g, name):
    """Strongest relevant record in this resident's notebook; never consult the private file."""
    memories = g.people[name]["memory"]
    receipt = None
    reminder = None
    relay = None
    for note in reversed(memories):
        if note["tag"] not in ("notice", "receipt_read", "receipt_copy_read", "receipt_relay"):
            continue
        row = g.data["log"][int(note["source"][1:]) - 1]
        if note["tag"] in ("receipt_read", "receipt_copy_read") and receipt is None:
            receipt = row
        elif note["tag"] == "notice" and row.get("photo") != "published" and reminder is None and flags_missing_date(row["text"]):
            reminder = row
        elif row.get("dateQuestion") and row["to"] == name and relay is None:
            relay = row
    if receipt and reminder:
        return "date_gap", dict(reminder, signers=receipt.get("signers", []), receiptId=receipt["id"])
    if relay:
        return "date_gap", relay
    for tag in (
        "receipt_read",
        "receipt_copy_read",
        "photo_signature",
        "photo_talk",
        "receipt_relay",
        "photo_seen",
        "photo_copy",
        "photo_heard",
    ):
        for note in reversed(memories):
            if note["tag"] != tag:
                continue
            e = g.data["log"][int(note["source"][1:]) - 1]
            if tag in ("photo_talk", "receipt_relay") and e["to"] != name:
                continue
            return tag, e
    return "", None


def intention(g, name, item):
    tag, e = item
    p = g.people[name]
    if not e or p["shift"] in ON_DUTY or p["plan"]:
        return WORK
    # Stable across the day: reevaluating an unchanged account must not reroll a mind.
    urgency = p["concern"] + (g._roll(name, "追问意愿", hour=8) - 50) // 2
    official_trust = p["trust"].get("市长", 50)
    if tag == "date_gap":
        target = date_target(g, name, e)
        if urgency <= p["trust"].get(e["from"], 48) - 4:
            return WORK
        return MAYOR if target == "市长" else PEER
    if tag in ("receipt_read", "receipt_copy_read"):
        signers = e.get("signers", [])
        strongest = max((p["trust"].get(s, 50) for s in signers), default=25)
        return MAYOR if urgency > (official_trust + strongest)//2 + 12 else WORK
    if tag == "photo_signature":
        return MAYOR if urgency > official_trust + 12 else WORK
    sender_trust = p["trust"].get(e["from"], 48)
    if urgency <= sender_trust - 4:
        return WORK
    if e["from"] == name or urgency > official_trust + 5:
        return MAYOR
    return PEER


def morning_plans(g, c):
    plans = c["morningPlans"] = {}
    for n, p in g.people.items():
        item = evidence(g, n)
        plans[n] = intention(g, n, item)
        if item[1]:
            g._event(
                "decision",
                n,
                "",
                "看板前的打算：" + plans[n] + "。",
                photo="morning_plan",
                intended=plans[n],
                because=item[1]["id"],
            )


def visit_board(g, n, boards):
    p = g.people[n]
    item = evidence(g, n)
    visit = (
        not p["plan"]
        and p["shift"] not in ON_DUTY
        and g._roll(n, "路过换班板", hour=8) < p["energy"] // 3 + (12 if item[1] else 0)
    )
    if visit:
        g._move(n, boards[ROSTER[n]["部门"]], "到换班板查看交接记录")
        g._read_board(n)
    else:
        g._move(n, ROSTER[n]["地点"], "回本岗接早班")


def midday(g):
    for n, p in g.people.items():
        lunch = (
            not p["plan"]
            and p["shift"] not in ON_DUTY
            and g._roll(n, "食堂午饭") < p["energy"]
        )
        place = "中层食堂" if lunch else ROSTER[n]["地点"]
        g._move(n, place, "吃午饭" if lunch else "在本岗休息")


def lunch_talk(g, c, slot):
    # Both participants use this lunch break once. A listener cannot start a chain in the same break.
    busy = c.setdefault("lunchBusy", [])
    for n in sorted(g.people, key=lambda n: g._roll(n, "午饭先后", hour=12)):
        if g._roll(n, "午饭先后", hour=12) // 20 != slot or n in busy:
            continue
        tag, e = evidence(g, n)
        p = g.people[n]
        if not e or g._roll(n, "午间开口", hour=12) >= p["energy"] - p["concern"] // 2:
            continue
        peers = [
            peer
            for peer, q in g.people.items()
            if peer != n and peer not in busy and q["place"] == p["place"]
        ]
        if not peers:
            continue
        peer = max(
            peers, key=lambda k: p["trust"].get(k, 48) + g._roll(k, "饭友" + n, hour=12) // 4
        )
        if tag == "date_gap":
            words = ("我读了回执和市长的提醒。回执没有给出拍摄年月。" if e["kind"] == "notice"
                     else "我听" + e["from"] + "提过，拍摄年月还有待核实。")
        elif tag == "receipt_read":
            words = "我亲眼读了换班板上的回执。" + e["account"]
        elif tag == "receipt_copy_read":
            words = "我亲眼读了寄到我手里的回执副本。" + e["account"]
        elif tag == "photo_signature":
            words = "昨晚我签过这一句：" + e["text"]
        elif tag in ("photo_seen", "photo_copy"):
            words = "我自己看过：" + e["text"]
        else:
            words = e["from"] + "告诉我：“" + e["text"] + "”"
        talk = g._talk(n, peer, words, "receipt_relay")
        talk.update(photo="receipt_relay", because=e["id"])
        if tag == "date_gap":
            talk["dateQuestion"] = True
        busy.extend((peer, n))


def decide(g, c, n):
    activity = assess(g, c, n)
    g._move(n, ROSTER[n]["地点"], activity)


def assess(g, c, n):
    item = evidence(g, n)
    plan = intention(g, n, item)
    old = c["morningPlans"][n]
    tag, source = item
    if not source:
        return "午后回本岗值班"
    previous = c.setdefault("assessments", {}).get(n)
    if previous:
        if previous["source"] == source["id"]:
            return "回本岗值班"
        old = previous["plan"]
    c["assessments"][n] = {"source": source["id"], "plan": plan}
    reason = {
        "receipt_read": "我读了公示原文",
        "receipt_copy_read": "我亲眼对过寄来的回执副本",
        "photo_signature": "我自己签过字",
        "photo_seen": "我亲自看过照片",
        "photo_copy": "我只见过描图",
    }.get(tag)
    if tag == "date_gap":
        reason = ("我对照了回执和自己读到的补充通告，拍摄年月仍没有依据" if source["kind"] == "notice"
                  else "我听" + source["from"] + "提到拍摄年月没有核实")
    if reason is None:
        reason = "我听" + source["from"] + "讲过"
    if plan != old or tag == "date_gap":
        choice = old + " → " + plan if old != plan else "我仍打算" + plan
        decision = g._event(
            "decision",
            n,
            "",
            f"{choice}。{reason}。",
            photo="assessment",
            before=old,
            after=plan,
            because=source["id"],
        )
        if "receiptId" in source:
            decision["receiptId"] = source["receiptId"]
        g._remember(n, "photo_reconsider", decision["text"], decision["id"])
    if plan == WORK:
        return "回本岗值班"
    if tag == "date_gap":
        recipient = date_target(g, n, source)
        text = "我读了回执和补充通告。" if source["kind"] == "notice" else "你提到拍摄年月还没核实。"
        text += "你手里的材料能核到拍摄年月吗？查不到的话，你能确认哪一项？"
    elif plan == MAYOR:
        recipient = "市长"
        if tag == "receipt_read":
            text = "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
        elif tag == "receipt_copy_read":
            text = "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
        elif tag in ("photo_seen", "photo_signature", "photo_copy"):
            text = "我只愿为自己见过的部分作证。请让我核对最终登记的原文。"
        else:
            text = "我听" + source["from"] + "谈过旧照片。能让我看一眼核对记录吗？"
    else:
        recipient = source["from"]
        text = "你说的旧照片那件事，是亲眼看的，还是听谁说的？方便把依据给我看看吗？"
    e = g._letter(n, recipient, text, "photo_enquiry")
    e.update(photo="enquiry", because=source["id"], before=old, after=plan)
    if recipient == "市长":
        e["asksFor"] = "dating" if tag in ("date_gap", "receipt_read", "receipt_copy_read") else "record"
    if tag == "date_gap":
        e["dateQuestion"] = True
        if "receiptId" in source:
            e["receiptId"] = source["receiptId"]
    return "投出核实信后回岗"


def asks_for_record(g, request):
    if "asksFor" in request:
        return request["asksFor"] == "record"
    # Older enquiries identify the evidence behind the question, before the field existed.
    source = g.data["log"][int(request["because"][1:]) - 1]
    return not request.get("dateQuestion") and source.get("photo") not in ("receipt_read", "copy_read")


def open_attachments(g, c):
    remaining = []
    for source in c["unreadCopies"]:
        letter = g.data["log"][int(source[1:]) - 1]
        name = letter["to"]
        person = g.people[name]
        if person["shift"] in ON_DUTY or person["plan"]:
            remaining.append(source)
            continue
        read = g._event("decision", name, "", "拆开市长的回信，读了附页上的核对回执。",
                        photo="copy_read", because=source, place=person["place"],
                        account=letter["account"], signers=letter["signers"])
        g._remember(name, "receipt_copy_read", read["text"], read["id"])
        assess(g, c, name)
    c["unreadCopies"] = remaining


def close(g, c):
    for request in list(g.data["log"]):
        if request.get("photo") != "enquiry" or request["to"] not in g.people:
            continue
        sender, receiver = request["to"], request["from"]
        p = g.people[sender]
        _, source = evidence(g, sender)
        if not source or g._roll(sender, "收班回信" + receiver) >= (
            p["energy"] + p["trust"].get(receiver, 48) - p["concern"]
        ):
            continue
        answer, proof = testimony(g, sender, request["text"])
        response = g._letter(sender, receiver, answer, "photo_peer_answer")
        response.update(photo="peer_answer", because=proof, replyTo=request["id"])
    mail = [e for e in g.data["log"] if e.get("photo") == "enquiry" and e["to"] == "市长"]
    senders = "、".join(dict.fromkeys(e["from"] for e in mail))
    text = "回执已张贴。" if c["filing"] == "post" else "回执留在市长私档。"
    text += "今天来信的人：" + senders + "。" if mail else "今天没有居民就回执来信。"
    g.data["outcome"] = dict(won=True, title="旧照片 · 次日收班", text=text)


def tick(g, c, boards):
    minute = g.minute
    # Older day-two saves have already processed whole groups at 08:00, 12:00 or 16:00.
    completed_hour = c.get("legacyThroughHour", 0)
    if minute == 8 * 60:
        morning_plans(g, c)
    if 8 * 60 <= minute < 12 * 60 and completed_hour < 8:
        slot = (minute - 8 * 60) // 15
        for name in g.people:
            visit_slot = g._roll(name, "早班空档", hour=8) // 8
            if slot == visit_slot:
                visit_board(g, name, boards)
            elif slot == visit_slot + 1 and evidence(g, name)[0] in ("receipt_read", "date_gap"):
                decide(g, c, name)
    if minute == 12 * 60:
        midday(g)
    if 12 * 60 <= minute <= 13 * 60 and completed_hour < 12:
        lunch_talk(g, c, (minute - 12 * 60) // 15)
    if 14 * 60 <= minute < 17 * 60 and completed_hour < 16:
        slot = (minute - 14 * 60) // 15
        for name in g.people:
            if slot == g._roll(name, "午后空档", hour=14) % 12:
                decide(g, c, name)
    if c.get("unreadCopies"):
        open_attachments(g, c)
    if minute == 18 * 60:
        close(g, c)
