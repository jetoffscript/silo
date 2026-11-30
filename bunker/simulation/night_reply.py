"""轮值居民收到的期限答复，按实际投递记录每个人的来源与转告机会。"""
import re

from bunker.simulation.term import DURATIONS
from bunker.simulation.world import ROSTER

DIRECT = "市长"
KEEP = "自己留存"
TERM_ANSWER = re.compile(
    r"(?:(?:按(?:照)?原约定[，, ]*)?(?P<single>只试(?:行)?一班)|(?:按原排班[，, ]*)?继续(?:联班)?三班)[。！!]?"
)


def contacts(game, name):
    person = game.world.people[name]
    colleagues = [n for n in game.world.people if n != name and
                  (n in person.trust or (n in game.term.crew and ROSTER[n]["部门"] == ROSTER[name]["部门"]))]
    return sorted(colleagues, key=lambda n: -person.trust.get(n, 50))


def learn(game, recipient, via, mail):
    known = game.night.answers
    previous = known.get(recipient)
    if previous and previous["mail"] >= mail:
        return
    deadline = game.night.milestones()[-1]
    known[recipient] = {"mail": mail, "via": via, "due": game.minutes + 1 if game.minutes + 1 < deadline else None}


def local_answer(game, name):
    entry = game.night.answers.get(name)
    if not entry:
        return ""
    via = entry["via"]
    origin = "市长私下回复我" if via == DIRECT else f"{via}向我转述市长的答复"
    return f"{origin}：「{game.mayor_mail[entry['mail']]['text']}」。"


def changes_term(game, name):
    mail = game.night.answers[name]["mail"]
    answer = TERM_ANSWER.fullmatch(game.mayor_mail[mail]["text"])
    duration = 1 if answer.group("single") else 3
    return duration != DURATIONS[game.term.command]


def process_relays(game):
    outgoing = []
    for name, entry in game.night.answers.items():
        if entry["due"] != game.minutes:
            continue
        if game.pump.occupied(name):
            entry["due"] = game.minutes + 1
            continue
        entry["due"] = None
        peers = [n for n in contacts(game, name) if n != entry["via"]]
        if not peers:
            continue
        targets = {"转告" + n: n for n in peers}
        person = game.world.people[name]
        details = "、".join(f"{n}（{ROSTER[n]['岗位']}，信任{person.trust.get(n, 50)}）" for n in peers)
        text = local_answer(game, name)
        task = (f"你是{ROSTER[name]['岗位']}。{text}你可以决定怎样处理自己收到的这段话。"
                f"想一想谁的交班用得上这句话，是否值得由你转述，也可以自己留存。你能联系：{details}。")
        choice, _, seq = game.civic_decision(name, "是否转告市长排班答复", task, [KEEP, *targets], KEEP)
        if choice in targets:
            outgoing.append((name, targets[choice], entry["mail"], text, seq))
    for sender, recipient, mail, text, seq in outgoing:
        game.world.private_message(sender, recipient, text, "市长排班答复转述", decision_seq=seq)
        learn(game, recipient, sender, mail)
