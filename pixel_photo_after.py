"""Residents revisit their own plans after the hearing, using only local evidence."""
from world import ROSTER
from pixel_society import ON_DUTY

WORK = "照常值班"
PEER = "向消息来源核实"
MAYOR = "向市长索取说明"


def evidence(g, name):
    """Strongest relevant record in this resident's notebook; never consult the private file."""
    memories = g.people[name]["memory"]
    for tag in (
        "receipt_read",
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
    if tag == "receipt_read":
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


def morning(g, c, boards):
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
        visit = (
            not p["plan"]
            and p["shift"] not in ON_DUTY
            and g._roll(n, "路过换班板") < p["energy"] // 3 + (12 if item[1] else 0)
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
    # Only accounts already known before lunch can initiate this round of conversation.
    before = {n: evidence(g, n) for n in g.people}
    busy = set()
    for n in sorted(g.people, key=lambda n: g._roll(n, "午饭先后")):
        tag, e = before[n]
        p = g.people[n]
        if n in busy or not e or g._roll(n, "午间开口") >= p["energy"] - p["concern"] // 2:
            continue
        peers = [
            peer
            for peer, q in g.people.items()
            if peer != n and peer not in busy and q["place"] == p["place"]
        ]
        if not peers:
            continue
        peer = max(
            peers, key=lambda k: p["trust"].get(k, 48) + g._roll(k, "饭友" + n) // 4
        )
        if tag == "receipt_read":
            words = "我亲眼读了换班板上的回执。" + e["account"]
        elif tag == "photo_signature":
            words = "昨晚我签过这一句：" + e["text"]
        elif tag in ("photo_seen", "photo_copy"):
            words = "我自己看过：" + e["text"]
        else:
            words = e["from"] + "告诉我：“" + e["text"] + "”"
        talk = g._talk(n, peer, words, "receipt_relay")
        talk.update(photo="receipt_relay", because=e["id"])
        busy.update((peer, n))


def decide(g, c):
    for n in g.people:
        item = evidence(g, n)
        plan = intention(g, n, item)
        old = c["morningPlans"][n]
        tag, source = item
        if not source:
            g._move(n, ROSTER[n]["地点"], "午后回本岗值班")
            continue
        reason = {
            "receipt_read": "我读了公示原文",
            "photo_signature": "我自己签过字",
            "photo_seen": "我亲自看过照片",
            "photo_copy": "我只见过描图",
        }.get(tag)
        if reason is None:
            reason = "我听" + source["from"] + "讲过"
        if plan != old:
            decision = g._event(
                "decision",
                n,
                "",
                f"{old} → {plan}。{reason}。",
                photo="assessment",
                before=old,
                after=plan,
                because=source["id"],
            )
            g._remember(n, "photo_reconsider", decision["text"], decision["id"])
        if plan == WORK:
            g._move(n, ROSTER[n]["地点"], "回本岗值班")
            continue
        if plan == MAYOR:
            recipient = "市长"
            if tag == "receipt_read":
                text = "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
            elif tag in ("photo_seen", "photo_signature", "photo_copy"):
                text = "我只愿为自己见过的部分作证。请让我核对最终登记的原文。"
            else:
                text = "我听" + source["from"] + "谈过旧照片。能让我看一眼核对记录吗？"
        else:
            recipient = source["from"]
            text = "你说的旧照片那件事，是亲眼看的，还是听谁说的？方便把依据给我看看吗？"
        e = g._letter(n, recipient, text, "photo_enquiry")
        e.update(photo="enquiry", because=source["id"], before=old, after=plan)
        g._move(n, ROSTER[n]["地点"], "投出核实信后回岗")


def close(g, c):
    for request in list(g.data["log"]):
        if request.get("photo") != "enquiry" or request["to"] not in g.people:
            continue
        sender, receiver = request["to"], request["from"]
        p = g.people[sender]
        tag, source = evidence(g, sender)
        if not source or g._roll(sender, "收班回信" + receiver) >= (
            p["energy"] + p["trust"].get(receiver, 48) - p["concern"]
        ):
            continue
        if tag == "receipt_read":
            answer = "我在" + source["place"] + "亲读了这份回执：" + source["account"]
        elif tag in ("photo_seen", "photo_signature", "photo_copy"):
            answer = "我能确认自己的这份记录：" + source["text"]
        else:
            answer = "我也是听" + source["from"] + "这么说的。"
        response = g._letter(sender, receiver, answer, "photo_peer_answer")
        response.update(
            photo="peer_answer", because=source["id"], replyTo=request["id"]
        )
    mail = [e for e in g.data["log"] if e.get("photo") == "enquiry" and e["to"] == "市长"]
    senders = "、".join(e["from"] for e in mail)
    text = "回执已张贴。" if c["filing"] == "post" else "回执留在市长私档。"
    text += "今天来信的人：" + senders + "。" if mail else "今天没有居民就回执来信。"
    g.data["outcome"] = dict(won=True, title="旧照片 · 次日收班", text=text)
