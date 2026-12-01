"""Ground answers about the hearing in this speaker's own delivered and observed records."""
import re


DATE_FIELD = r"(?:拍摄|拍照)(?:年月|时间|日期|年份)"
DATE_GAP = re.compile(r"(?:缺(?:少|了)?|没(?:有|写|记)|未(?:写|记|核实))" + DATE_FIELD
                      + "|" + DATE_FIELD + r"(?:缺失|不详|不明|未核实|未知|没写)")


def flags_missing_date(text):
    """Recognize an asserted gap. A hypothetical or a question supplies no new finding."""
    for clause in re.findall(r"[^。！？!?；;\n]+[。！？!?；;]?", text):
        if not any(word in clause for word in ("回执", "照片", "合影")):
            continue
        if re.search(r"[？?]|如果|假如|是否|有没有|难道|据说|听说|并非|不是|并未缺|没有缺|不缺", clause):
            continue
        if DATE_GAP.search(clause):
            return True
    return False


def testimony(g, n, text, parent=None):
    names_object = any(w in text for w in ("照片", "合影", "原件", "回执", "公示", "补充通告", "副本"))
    asks_source = any(w in text for w in ("谁告诉", "听谁", "谁说", "谁提", "从谁", "消息来源"))
    asks_date = any(w in text for w in ("补充通告", "拍摄年月", "拍摄日期"))
    photo_thread = parent and (parent.get("photo") or any(w in parent["text"] for w in ("照片", "合影", "回执副本")))
    if not (names_object or asks_date or asks_source and photo_thread):
        return None

    # Retain each physical observation separately. Reading a copy later cannot erase
    # the identity of an earlier teller or create a memory of handling the original.
    own = {}
    tellers = []
    date_reports = []
    for note in g.people[n]["memory"]:
        tag = note["tag"]
        row = g.data["log"][int(note["source"][1:]) - 1]
        if tag in ("photo_heard", "photo_talk", "receipt_relay", "photo_peer_answer"):
            if row["to"] != n:
                continue
            tellers.append(row)
        elif tag == "delegated" and any(w in row["text"] for w in ("照片", "合影", "回执")):
            tellers.append(row)
        if tag == "photo_peer_answer":
            request = g.data["log"][int(row["replyTo"][1:]) - 1]
            if request.get("dateQuestion"):
                date_reports.append((row["from"] + "回信说：“" + row["text"] + "”", row["id"]))
        elif tag == "receipt_relay" and row.get("dateQuestion"):
            date_reports.append(("我听" + row["from"] + "提过拍摄年月还没核实。", row["id"]))
        elif tag == "notice" and row.get("photo") != "published" and flags_missing_date(row["text"]):
            date_reports.append(("我在换班板上读过市长的补充：“" + row["text"] + "”", row["id"]))
        own[tag] = row

    if asks_date and date_reports:
        return date_reports[-1]
    if "补充通告" in text and not re.search(DATE_FIELD, text):
        return "我还没读到这份补充，也没人向我转述。", None
    if asks_date:
        if signed := own.get("photo_signature"):
            statement = signed["text"].removeprefix("在回执署名：").rstrip("。")
            return f"我签下的是“{statement}”。我手里的记录不能确认拍摄年月。", signed["id"]
        if seen := own.get("photo_seen"):
            return "原件的日期角缺了，我不能从照片上读出拍摄年月。", seen["id"]
        paper = own.get("receipt_copy_read") or own.get("receipt_read")
        if paper:
            return "我能对照的回执写的是：" + paper["account"].rstrip("。") + "。我手头没有可核的拍摄年月。", paper["id"]
        if tellers:
            source = tellers[-1]
            return source["from"] + "跟我讲过这件事。我没有能独立确认拍摄年月的材料。", source["id"]
        return "我手里没有能核对拍摄年月的记录。", None
    asks_about_object = ("原件" in text or any(w in text for w in ("亲眼", "亲自", "亲手"))
                         and any(w in text for w in ("合影", "照片")))
    if asks_source and tellers and not asks_about_object:
        source = tellers[0] if any(w in text for w in ("最早", "最先", "起初", "一开始")) else tellers[-1]
        return source["from"] + "告诉我：“" + source["text"] + "”", source["id"]
    attachment = own.get("photo_attachment")
    read_copy = own.get("receipt_copy_read")
    if "副本" in text and not any(w in text for w in ("原件", "亲眼见过照片")):
        if read_copy:
            return "我已经读过市长寄来的回执副本：" + read_copy["account"], read_copy["id"]
        if attachment:
            return "信收到了，附页还没拆开核对。", attachment["id"]
        return "我还没收到回执副本。", None
    if any(w in text for w in ("认出", "核过", "签名", "背号")) and (signed := own.get("photo_signature")):
        return signed["text"], signed["id"]
    if asks_about_object:
        if seen := own.get("photo_seen"):
            return "我亲眼看过原件。" + seen["text"], seen["id"]
        if sketch := own.get("photo_copy"):
            return "我没亲眼见过原件，桌上只有正面描图。", sketch["id"]
        if read_copy:
            return "我没亲眼见过照片原件，读过的是市长寄来的回执副本。", read_copy["id"]
        if read := own.get("receipt_read"):
            return "我没亲眼见过照片原件，只在" + read["place"] + "读过回执。", read["id"]
        if tellers:
            source = tellers[-1]
            return "我没亲眼见过原件，是" + source["from"] + "告诉我的。", source["id"]
        return "我没亲眼见过原件，也没听人说过这张照片。", None
    if read_copy:
        return "我读过市长寄来的回执副本：" + read_copy["account"], read_copy["id"]
    if read := own.get("receipt_read"):
        return "我在" + read["place"] + "亲眼读过回执：" + read["account"], read["id"]
    if tellers:
        source = tellers[-1]
        return source["from"] + "告诉我：“" + source["text"] + "”", source["id"]
    for tag in ("photo_seen", "photo_copy"):
        if record := own.get(tag):
            return record["text"], record["id"]
    return "我没见过原件，也没有收到关于照片的转述。", None
