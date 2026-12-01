"""Export the seed-2 photo case as a static, player-visible branching replay."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bunker.pixel.server import Session

REMINDER = "请留意回执缺了拍摄年月"


def export(path):
    with TemporaryDirectory() as directory:
        session = Session(Path(directory) / "slot.json", offline=True)
        pages = {}

        def act(kind, **fields):
            return session.action(dict(type=kind, **fields))

        def restore(checkpoint):
            session.world = session.restore(checkpoint)

        def record(key, state, heading, rows, image, actions):
            letters = []
            for e in rows:
                address = e["from"]
                if e["to"] and e["to"] != "市长":
                    address += " → " + e["to"]
                letters.append(dict(sender=address, time=e["time"], text=e["text"]))
            pages[key] = dict(day=state["day"], time=state["time"], heading=heading,
                              letters=letters, image=image, actions=actions)

        def finish(key, state, venue, previous_choice):
            mail = [e for e in state["inbox"] if e["day"] == state["day"]]
            controls = [(key + "-audit", "收班后旁听"), (previous_choice, "回到上一次抉择"),
                        ("start", "回到第一天早晨")]
            record(key, state, state["outcome"]["text"], mail, venue, controls)
            evidence = [e for e in session.world.data["log"] if e["day"] == state["day"]
                        and (e.get("photo") in ("receipt_read", "receipt_relay", "enquiry", "peer_answer",
                                                "assessment", "copy_read", "attachment")
                             or REMINDER in e["text"])]
            record(key + "-audit", state, "次日见闻", evidence, venue,
                   [(key, "回市长办公室"), (previous_choice, "回到上一次抉择")])

        def play_day(key, state, venue, end_key, previous_choice, *, posted=False):
            """Forward both speed controls to the same end; fork only from an arrived letter."""
            index = 0
            while True:
                previous = {e["id"] for e in state["events"]}
                next_state = act("advance", target="step")
                if next_state["outcome"]:
                    finish(end_key, next_state, venue, previous_choice)
                    return
                index += 1
                next_key = f"{end_key}-step-{index}"
                prior_actions = pages[key]["actions"]
                step = next(i for i, (_, label) in enumerate(prior_actions) if label == "一步")
                prior_actions[step] = (next_key, "一步")
                fresh = [e for e in next_state["events"] if e["id"] not in previous]
                mail = [e for e in fresh if e.get("photo") == "enquiry" and e["to"] == "市长"]
                actions = [(end_key, "一步"), (end_key, "到交班")]
                record(next_key, next_state, "市长收到来信" if mail else "换班板记录", fresh, venue, actions)
                checkpoint = session.dump()

                # The office can act on mail received now. Other residents' intentions
                # and hidden dates are never consulted to offer an action.
                if not posted and any(e.get("asksFor") == "dating" for e in mail):
                    notice_key = next_key + "-notice"
                    actions.insert(0, (notice_key, "在下层张贴“" + REMINDER + "”"))
                    pages[next_key]["decision"] = notice_key
                    filed = act("notice", postedAt="下层换班板", text=REMINDER)
                    notice_end = notice_key + "-end"
                    record(notice_key, filed, "补充通告已张贴", [filed["board"][-1]], "workshop",
                           [(notice_end, "一步"), (notice_end, "到交班"), (next_key, "回到张贴前")])
                    play_day(notice_key, filed, venue, notice_end, next_key, posted=True)
                    restore(checkpoint)
                by_id = {e["id"] for e in mail}
                for order in next_state["orders"]:
                    if not order["id"].startswith("photo/send/") or order["id"].split("/")[-1] not in by_id:
                        continue
                    copy_key = next_key + "-copy-" + order["id"].split("/")[-1]
                    actions.insert(0, (copy_key, order["label"]))
                    pages[next_key]["decision"] = copy_key
                    sent = act("order", id=order["id"])
                    attachment = sent["events"][-1]
                    copy_end = copy_key + "-end"
                    record(copy_key, sent, "回执副本已寄出", [attachment], venue,
                           [(copy_end, "一步"), (copy_end, "到交班"), (next_key, "回到投信前")])
                    play_day(copy_key, sent, venue, copy_end, next_key, posted=posted)
                    restore(checkpoint)
                state, key = next_state, next_key

        start = act("new", mode="campaign", opening="photo", seed=2)
        morning = session.dump()
        venues = [(o["id"].split("/")[-1], o["label"]) for o in start["orders"]]
        record("start", start, "一张原件，两个核对地点", start["inbox"], "workshop",
               [(v + "-booked", label) for v, label in venues])
        for venue, _ in venues:
            restore(morning)
            booked = act("order", id="photo/" + venue)
            booking = venue + "-booked"
            record(booking, booked, booked["board"][-1]["text"], [], venue,
                   [(venue, "一步"), (venue, "到交班"), ("start", "重选地点")])
            previous = {e["id"] for e in booked["events"]}
            state = act("advance", target="step")
            if not state["awaitingPhotoChoice"]:
                sent = booking + "-invite"
                pages[booking]["actions"][0] = (sent, "一步")
                record(sent, state, "核对邀请已寄出", [e for e in state["events"] if e["id"] not in previous],
                       venue, [(venue, "一步"), (venue, "到交班")])
                state = act("advance", target="shift")
            evening = session.dump()
            choices = [(venue + "-" + o["id"].split("/")[-1] + "-filed", o["label"]) for o in state["orders"]]
            record(venue, state, "核对桌送来了回执", [e for e in state["inbox"] if e.get("photo") == "receipt"],
                   venue, choices)
            for filing in ("file", "post"):
                restore(evening)
                filed = act("order", id="photo/" + filing)
                end_key = venue + "-" + filing
                filing_key = end_key + "-filed"
                record(filing_key, filed, "回执已在三层张贴" if filing == "post" else "回执已存入私档",
                       [], venue, [(end_key, "一步"), (end_key, "到交班"), (venue, "回到核对桌")])
                play_day(filing_key, filed, venue, end_key, venue)

    path.write_text("const photoReplay = " + json.dumps(pages, ensure_ascii=False, indent=2)
                    + ";\n", encoding="utf-8")


if __name__ == "__main__":
    export(ROOT / "docs" / "demo" / "replay.js")
