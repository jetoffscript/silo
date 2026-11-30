"""One evening's photograph hearing. Custody, eyesight, hearsay and testimony are distinct."""
from bunker.pixel import photo_after as aftermath
from bunker.simulation.world import ROSTER
from bunker.pixel.society import ON_DUTY
from bunker.pixel.whereabouts import stamp
from bunker.pixel.perspective import visible_to_mayor

VENUES = {"archive": "上层档案室", "canteen": "中层食堂"}
MAYOR = "市长"
FACE = "树下有两个人，照片缺了日期角，背面有冲印号 18-7。"


def mark(event, kind, source=None):
    event["photo"] = kind
    if source:
        event["because"] = source
    return event["id"]


def open_case(g):
    def duty(dept, purpose):
        pool = [n for n in g.people if ROSTER[n]["部门"] == dept]
        return max(pool, key=lambda n: g._roll(n, purpose))

    holder = duty("机械部", "工具柜开柜轮值")
    family = duty("农场", "家中留有旧合影")
    clerk = next(n for n in g.people if ROSTER[n]["地点"] == VENUES["archive"])
    case = g.data["photo"] = dict(
        holder=holder,
        family=family,
        clerk=clerk,
        venue="",
        invited=[],
        origins={},
        signed={},
        material="",
        attending=[],
    )
    g._move(holder, "机械部工具间", "清点工具柜")
    found = mark(g._action(holder, "开柜拾到旧合影。" + FACE, "photo_seen"), "seen")
    case["origins"][holder] = found
    for n, request in [
        (clerk, "请带原件到上层档案室。冲印号簿不能外借，我能查背号。"),
        (family, "我家留过一张相似的合影，今晚我只能在中层食堂看。请让我当面辨认。"),
    ]:
        heard = mark(
            g._letter(holder, n, "我在工具柜找到一张两人站在树下的照片。", "photo_heard"), "heard", found
        )
        case["origins"][n] = heard
        mark(g._letter(n, MAYOR, request, "photo_request"), "request", heard)


def orders(g):
    c = g.data["photo"]
    if g.data["outcome"] or c.get("filing"):
        return []
    if g.hour == 8:
        return [
            dict(id="photo/" + k, label="安排在" + v)
            for k, v in VENUES.items()
            if k != c["venue"]
        ]
    if g.hour == 18:
        return [
            dict(id="photo/file", label="将回执存入市长私档"),
            dict(id="photo/post", label="在三层换班板公布这张回执"),
        ]
    return []


def brief(g):
    c = g.data["photo"]
    if g.data["outcome"]:
        return g.data["outcome"]["text"]
    if c.get("filing"):
        return ("回执已在三层张贴。" if c["filing"]=="post" else "回执留在市长私档。") + "可以推进到次日收班，留意居民来信。"
    if g.hour == 18:
        return c["receipt"] + "　请选择公开回执或私下存档。"
    if not c["venue"]:
        return "朱丽叶越过山丘后，下层找到一张旧合影。读两封来信，再选今晚的核对地点。只有一张原件，两场赶不及。"
    if not c["invited"]:
        return "地点已定，中午寄出邀请。点「一步」推进到下一件市长可见的事。"
    return "邀请已寄出。可以写信问居民，也可以等核对桌送来回执。"


def order(g, key):
    c = g.data["photo"]
    if key not in [row["id"] for row in orders(g)]:
        raise ValueError("这一项现在不能签。")
    choice = key.split("/")[1]
    if choice in VENUES:
        c["venue"] = choice
        g._post(MAYOR, "今晚旧照片核对桌设在" + VENUES[choice] + "。", "order")
        return
    if choice == "post":
        posting = g._post(MAYOR, c["receipt"], "notice")
        posting["signers"] = list(c["signed"])
        mark(posting, "published", c["paper"])
    c["filing"] = choice


def invitations(g, c):
    # A corrected morning booking sends only the final invitation.
    core = [c["holder"], c["clerk"], c["family"]]
    for n in core:
        mark(
            g._letter(MAYOR, n, "今晚在" + VENUES[c["venue"]] + "核对旧照片。可带原件、描图或婉拒。"),
            "invite",
        )
    invited = list(core)
    for n in core:
        p = g.people[n]
        if g._roll(n, "私下转告") >= p["energy"] - p["concern"] // 3:
            continue
        peers = [
            peer
            for peer in g.people
            if peer not in invited and ROSTER[peer]["部门"] == ROSTER[n]["部门"]
        ]
        if not peers:
            continue
        peer = max(
            peers, key=lambda k: p["trust"].get(k, 48) + g._roll(k, "传话对象" + n) // 4
        )
        lead = (
            "我亲眼见过树下两人的照片。"
            if n == c["holder"]
            else "我听" + c["holder"] + "说找到一张合影，我还没看过。"
        )
        event = g._letter(
            n, peer, lead + "今晚在" + VENUES[c["venue"]] + "核对。", "photo_heard"
        )
        c["origins"][peer] = mark(event, "heard", c["origins"][n])
        invited.append(peer)
    c["invited"] = invited


def depart(g, c):
    venue = VENUES[c["venue"]]
    for n in c["invited"]:
        p = g.people[n]
        dept = ROSTER[n]["部门"]
        home = {"IT部": 3, "农场": 2, "机械部": 1}[dept]
        distance = abs(home - (3 if c["venue"] == "archive" else 2))
        score = (
            p["energy"]
            + (p["trust"].get(MAYOR, 50) - 50)
            - p["concern"] // 4
            - distance * 8
            + (12 if n in (c["holder"], c["clerk"], c["family"]) else 0)
        )
        attend = (
            p["shift"] not in ON_DUTY
            and not p["plan"]
            and not (n == c["family"] and distance)
            and g._roll(n, "能否赴约") < score + 15
        )
        what = ""
        if n == c["holder"]:
            c["material"] = (
                "absent"
                if not attend
                else "original"
                if g._roll(n, "出示原件") < score
                else "copy"
            )
            what = {"absent": "原件留柜", "copy": "原件留柜，只带正面描图", "original": "带上原件"}[
                c["material"]
            ]
        decision = g._event(
            "decision",
            n,
            "",
            ("赴约" if attend else "留在原岗") + ("，" + what if what else "") + "。",
        )
        mark(decision, "departure", c["origins"][n])
        g._remember(n, "photo_departure", decision["text"], decision["id"])
        if attend:
            c["attending"].append(n)
            g._move(n, venue, "到旧照片核对桌赴约")


def examine(g, c):
    room = VENUES[c["venue"]]
    seats = [n for n in c["attending"] if g.people[n]["place"] == room]
    material = c["material"]
    for n in seats:
        if material == "absent":
            continue
        p = g.people[n]
        if n != c["holder"] and g._roll(n, "是否上前翻看") >= p["energy"] + 25:
            continue
        original = material == "original"
        words = FACE if original else "只见到正面描图，背号和原件均未核。"
        view = mark(
            g._action(n, words, "photo_seen" if original else "photo_copy"),
            "seen" if original else "copy",
        )
        if n == c["clerk"] and c["venue"] == "archive" and original:
            statement = "核过原件背号 18-7，与本室冲印簿同批。"
        elif n == c["family"] and c["venue"] == "canteen" and original:
            statement = "我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
        else:
            statement = "我在桌上见过" + ("原件。" if original else "描图。")
        listeners = [peer for peer in seats if peer != n]
        if listeners:
            listener = max(
                listeners,
                key=lambda k: p["trust"].get(k, 48) + g._roll(k, "同桌" + n) // 5,
            )
            if (
                g._roll(n, "私下开口")
                < p["energy"] + p["trust"].get(listener, 48) // 2 - p["concern"] // 2
            ):
                note = g._talk(n, listener, statement, "photo_talk")
                mark(note, "talk", view)
        if (
            g._roll(n, "愿否具名")
            >= p["energy"] + p["trust"].get(MAYOR, 50) // 2 - p["concern"] // 2
        ):
            continue
        signature = g._action(n, "在回执署名：" + statement, "photo_signature")
        mark(signature, "signed", view)
        c["signed"][n] = statement
    note = {"original": "原件到桌", "copy": "仅有正面描图", "absent": "原件未到，未见描图"}[material]
    signatures = " ".join(n + "：" + v for n, v in c["signed"].items()) or "本场无人具名。"
    c["receipt"] = room + "核对回执：" + note + "。" + signatures
    c["paper"] = mark(g._letter("核对桌收件盘", MAYOR, c["receipt"]), "receipt")


def advance(g, target, boards):
    c = g.data["photo"]
    if not c["venue"]:
        raise ValueError("请先安排旧照片核对地点。")
    if c.get("paper") and not c.get("filing"):
        raise ValueError("回执已送达，请选择公布或存档。")
    if g.day == 2 and "minuteOfHour" not in c:
        c["legacyThroughHour"] = g.hour

    hearing = {12 * 60: invitations, 16 * 60: depart, 18 * 60: examine}
    while not g.data["outcome"]:
        offset = len(g.data["log"])
        minute = (g.minute + 15) % (24 * 60)
        g.data["hour"], c["minuteOfHour"] = divmod(minute, 60)
        if not minute:
            g.data["day"] += 1
        if not 8 * 60 <= minute <= 18 * 60:
            continue
        for p in g.people.values():
            p["route"] = [p["route"][-1]]

        if g.day == 1:
            if minute in hearing:
                hearing[minute](g, c)
                g._reply()
        else:
            aftermath.tick(g, c, boards)
        stamp(g)
        dawn = minute == 8 * 60
        if dawn and (listener := getattr(g, "on_morning", None)):
            listener(g)
        if c.get("paper") and not c.get("filing"):
            return
        if (target == "step" and any(visible_to_mayor(e) for e in g.data["log"][offset:])) or (target == "day" and dawn):
            return


def testimony(g, n, text):
    if any(word in text for word in ('回执','公示','公告','谁告诉','听谁')) and g.day==2:
        for tag in ('receipt_read','photo_peer_answer','receipt_relay'):
            for note in reversed(g.people[n]['memory']):
                if note['tag']==tag:
                    e=g.data['log'][int(note['source'][1:])-1]
                    if tag=='receipt_read':
                        return '我在'+e['place']+'亲眼读过：'+e['account'], e['id']
                    if e['to']==n:
                        return e['from']+'对我说：“'+e['text']+'”',e['id']
    if "照片" not in text and "合影" not in text and "原件" not in text:
        return None
    if any(w in text for w in ("谁告诉", "听谁", "听说", "谁说", "来源")):
        for note in reversed(g.people[n]["memory"]):
            if note["tag"] in ("photo_heard", "photo_talk"):
                origin = g.data["log"][int(note["source"][1:]) - 1]
                if origin["to"] == n:
                    return origin["from"] + "告诉我：“" + origin["text"] + "”", origin["id"]
    if any(word in text for word in ("认出", "核过", "签名", "背号")):
        signed = g._recent(n, "photo_signature")
        if signed:
            return signed[-1]["text"], signed[-1]["source"]
    for tag in ("photo_seen", "photo_copy", "photo_talk", "photo_heard"):
        notes = g._recent(n, tag)
        if notes:
            note = notes[-1]
            prefix = "我只收到过转述。" if tag == "photo_heard" else ""
            return prefix + note["text"], note["source"]
    return "我没见过原件，也没有收到关于照片的转述。", None
