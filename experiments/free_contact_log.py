"""离线逐局对照自主通信、居民下一项选择、实际签字和市长原信。"""
from collections import Counter, defaultdict
import hashlib
import gzip
import json

from free_contact_pairs import DIR, SAVE, SEEDS, SITES
from bunker.tools.audit import verify
from bunker.tools.reenact import reenact
from bunker.tools.replay import open_log, read_events

SOCIAL = {"主动联系同事", "处理自主来信"}
ACTIONS = {"pump_depart", "pump_arrival", "pump_start", "pump_entry", "kit_start", "kit_signed"}


def decisions(rows):
    return [r for r in rows if r["event"] == "resident_decision" and r["occasion"] not in SOCIAL]


def read_case(seed, site, mode, common):
    path = DIR / f"{seed}-{site}-{mode}.jsonl.gz"
    with open_log(path) as f:
        rows = list(read_events(f))
    assert not any(r["event"] in {"command", "model_error"} for r in rows)
    # Historical batches keep their own rules fingerprint and must still pass reenactment.
    with open_log(DIR / "2010-机械部-关.jsonl.gz") as reference:
        assert rows[0]["rules_digest"] == next(read_events(reference))["rules_digest"]
    checkpoint = next(r["checkpoint"] for r in rows if r["event"] == "session_restored").copy()
    assert checkpoint.pop("decision_seed") == seed
    assert checkpoint.pop("duty_site") == site
    assert checkpoint.pop("free_contact") == dict(enabled=mode == "开", letters=[], last={})
    assert checkpoint == common
    assert next(r["sha256"] for r in rows if r["event"] == "pair_origin") == hashlib.sha256(SAVE.read_bytes()).hexdigest()
    audit = verify(rows)
    assert not (audit.errors or audit.limits), (path, audit.errors, audit.limits)
    game, _ = reenact(rows)
    assert game.clock().endswith("20:12")
    return rows


def letters(rows):
    return [r for r in rows if r["event"] == "resident_message" and "letter_id" in r]


def work(r):
    if "text" in r:
        return r["text"]
    if r["event"] == "pump_depart":
        return f"{r['resident']}从{r['origin']}出发"
    return f"{r['resident']}在{r['location']}开始核对{r['point']}"


def at(r):
    return r["time"][-5:]


def escape(s):
    return str(s).replace("|", "｜").replace("<", "＜").replace(">", "＞").replace("\n", " ")


def row(*s):
    return "| " + " | ".join(escape(v) for v in s) + " |"


def metrics(rows):
    counts = Counter()
    for r in rows:
        k = r["event"]
        if k == "resident_message":
            counts["业务私信" if "letter_id" not in r else ("自主回信" if r["reply_to"] else "主动首信")] += 1
        elif k == "world_report":
            counts["市长来信"] += 1
        elif k in ("pump_depart", "kit_signed"):
            counts[k] += 1
        elif k == "resident_decision" and r["occasion"] in SOCIAL:
            counts["机会"] += 1
            if r["fallback"]:
                counts["回退"] += 1
            elif r["action"] == "不寄信":
                counts["不寄"] += 1
        elif k == "social_choice" and r["status"] != "送达":
            counts["正文无效"] += 1
    counts["巡检按时"] = int(any(r["event"] == "world_report" and "巡检按时完成" in r["text"] for r in rows))
    return counts


def after(msg, on, off):
    subs = [r for r in decisions(on) if r["resident"] == msg["recipient"] and r["seq"] > msg["seq"]]
    if not subs:
        return "窗内无后续业务决策"
    r = subs[0]
    match = next((d for d in decisions(off) if (d["time"], d["resident"], d["occasion"], d.get("seed"))
                  == (r["time"], r["resident"], r["occasion"], r.get("seed"))), None)
    closed = match["action"] if match else "无同刻同项"
    return f"{at(r)} {r['occasion']}　关「{closed}」／开「{r['action']}」"


def sender_work(msg, rows):
    evidence = [r for r in rows if r.get("resident") == msg["sender"] and r["event"] in ACTIONS]
    if not evidence:
        return "本窗没有此人的巡检或交接台工时记录"
    return "；".join(f"{at(r)} " + ("信前 " if r["seq"] < msg["seq"] else "信后 ") + work(r)
                    for r in evidence if r["event"] in {"pump_depart","pump_entry","kit_signed"}) or "有开工，未见签字"


def observed(rows):
    d = defaultdict(list)
    for r in rows:
        kind = r["event"]
        if kind == "resident_message":
            marker = f"私信{r['letter_id']}" if "letter_id" in r else "业务"
            s = f"{marker}　{r['sender']} → {r['recipient']}　{r['text']}"
        elif kind == "world_report":
            s = f"市长收到　{r['sender']}　{r['text']}"
        elif kind in ACTIONS:
            s = work(r)
        else:
            continue
        d[at(r)].append(f"#{r['seq']} {s}")
    return d


def report():
    common = json.loads(SAVE.read_text())
    del common["decision_seed"]
    totals = defaultdict(Counter)
    pairs = []
    desk_pairs = defaultdict(Counter)
    links = defaultdict(Counter)
    body = []
    for seed in SEEDS:
        for site in SITES:
            off, on = [read_case(seed, site, mode, common) for mode in ("关", "开")]
            for mode, case in (("关", off), ("开", on)):
                totals[(site, mode)].update(metrics(case))
            links[site].update((m["sender"], m["recipient"]) for m in letters(on))
            desk_pairs[site][(metrics(off)["kit_signed"], metrics(on)["kit_signed"])] += 1
            sig = lambda rows: "、".join(f"{r['resident']} {at(r)}" for r in rows if r["event"] in {"pump_entry", "kit_signed"})
            pairs.append(row(seed, site, len(letters(on)), sig(off), sig(on)))
            body.extend([f"### {seed} · {site}", "", f"[关闭原始记录]({seed}-{site}-关.jsonl.gz) · [开放原始记录]({seed}-{site}-开.jsonl.gz)", ""])
            if letters(on):
                body.extend([row("首信或回信", "实际正文", "收件人随后第一项业务选择", "发件人的巡检和交接台凭据"), "|---|---|---|---|"])
                for m in letters(on):
                    tag = f"（回第{m['reply_to']}封）" if m["reply_to"] else ""
                    body.append(row(f"{at(m)} #{m['seq']} {m['sender']} → {m['recipient']}{tag}", m["text"], after(m,on,off), sender_work(m,on)))
                body.append("")
            else:
                body.extend(["本局没有投递自主私信。", ""])
            body.extend([row("时刻", "关闭", "开放"), "|---|---|---|"])
            left, right = observed(off), observed(on)
            for t in sorted(left.keys() | right.keys()):
                body.append("| " + t + " | " + " | ".join("<br>".join(map(escape, d[t])) or "—" for d in (left,right)) + " |")
            body.append("")
    head = ["# 20:00 至 20:12 的自主通信对照", "",
            "24 名居民，从同一个第二班点名后的三班存档分支。种子 2010–2021，每个种子、部门各自成对，四局都只让时钟走十二分钟。原有业务私信两边都能送达。机械部用泵房和器材单，农场用苗圃和苗盘单。两项巡检各需两分钟，交接台核对需三分钟，20:08 截止。", "",
            "本地 Qwen2.5-1.5B-Instruct 四位量化，行动采样温度 1。下表统计实际投递和签字。每封新增私信后列出的选择只做同人、同刻、同项、同采样种子配对，不能单凭先后判断因果。正文中的承诺和声称办完的事均需用独立记录核实。模型原答、私有输入、未寄和回退保存在对应日志里。", "",
            row("12 局合计", "机械部关", "机械部开", "农场关", "农场开"), "|---|---:|---:|---:|---:|"]
    keys = [("机会","自主通信机会"), ("不寄","主动选不寄"), ("回退","选人输出无效"), ("正文无效","正文未投递"),
            ("主动首信","自主首信"), ("自主回信","自主回信"), ("业务私信","原有业务私信"),
            ("pump_depart","从外岗出发巡检人次"), ("巡检按时","两项均按时签完的局数"),
            ("kit_signed","交接台也有人签字的局数"), ("市长来信","实际进入市长收件箱")]
    for key, title in keys:
        head.append(row(title, *(totals[(site,mode)][key] for site in SITES for mode in ("关","开"))))
    head.extend(["", "把同一个种子逐对比较，交接单的结果如下。", "",
                 row("部门", "两局都留单", "两局都签", "开放后多签一张", "开放后少签一张"), "|---|---:|---:|---:|---:|"])
    for site in SITES:
        counts = desk_pairs[site]
        head.append(row(site, *(counts[pair] for pair in ((0,0),(1,1),(0,1),(1,0)))))
    head.extend(["", "开放通信后最常走的私信路线，按实际送达封数统计，含回信。", "",
                 row("机械部巡检局", "农场巡检局"), "|---|---|"])
    ranked = [[f"{s} → {r}　{count} 封" for (s,r),count in links[site].most_common(6)] for site in SITES]
    head.extend(row(*items) for items in zip(*ranked))
    head.extend(["", "## 四封信的实际后果", "",
                 row("开放局", "居民说了什么", "独立记录与同种子关闭局"), "|---|---|---|",
                 row("机械部 2012", "20:03 阿岚写给雪莉，决定去泵房并给仪表读数签字。",
                     "出发、抵达都能对上。20:05 陈冬已签仪表读数，阿岚 20:06 才到。关闭局也是陈冬签字。"),
                 row("农场 2014", "20:03 林禾写给农场值班员，打算在交接台签苗盘单。",
                     "林禾当场开工，20:06 亲笔签字。关闭局她与值班员都去了苗圃，苗盘单缺签。"),
                 row("农场 2019", "20:03 林禾写给周梨，说已安排去苗圃接单。",
                     "她随后动身去苗圃，交接台无人签字。关闭局林禾留台，20:06 签字。"),
                 row("机械部 2014", "顾言把排班问题私下发给档案值班员。",
                     "20:06 档案值班员选择私询顾言。关闭局同刻同一项决定是写给市长核实。")])
    head.extend(["", "## 每对存档的签字结果", "", "每格按签字时间列人，现场两张和交接台一张的具体单名、工时及回执见下方逐分钟记录。", "",
                 row("种子", "部门", "自主投递", "关闭时签字", "开放时签字"), "|---|---|---:|---|---|", *pairs,
                 "", "## 各局收发与工作", ""])
    probe_path = DIR / "收信复问.json.gz"
    if probe_path.exists():
        probe = json.loads(gzip.decompress(probe_path.read_bytes()))
        section = ["## 收信对当次工作的影响", "",
                   "逐个种子、部门和承办人取收信后第一次能看到该信的巡检或交接台选择。先用原输入和局部种子复现原答，再遮住本人收到的自主私信。保留本人已寄出的信、原有业务信、所在地、可选工作和其他人的既往行动。复问只核一次选择，后续世界未重新推进。", "",
                   row("种子", "部门", "收件人", "动作序号", "实际选择", "遮住来信后选择"), "|---|---|---|---:|---|---|"]
        for sample in probe:
            section.append(row(sample["seed"],sample["site"],sample["actor"],sample["seq"],sample["original_action"],
                               sample["masked_action"] + ("（回退）" if sample["masked_fallback"] else "")))
        head[-2:] = [*section, "", "## 各局收发与工作", ""]
    return "\n".join([*head, *body])


if __name__ == "__main__":
    print(report())
