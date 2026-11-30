"""Export the mayor's mail for all four paths through the offline photo scenario."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bunker.pixel.server import Session


def export(path):
    with TemporaryDirectory() as directory:
        session = Session(Path(directory) / "morning.json", offline=True)
        start = session.action(dict(type="new", mode="campaign", opening="photo", seed=2))
        session.action(dict(type="save"))
        pages = {}

        def record(key, state, heading, letters, image, actions):
            pages[key] = dict(day=state["day"], time=state["time"], heading=heading,
                              letters=[dict(sender=e["from"], time=e["time"], text=e["text"])
                                       for e in letters], image=image, actions=actions)

        venues = [(o["id"].split("/")[-1], o["label"]) for o in start["orders"]]
        record("start", start, "一张原件，两个核对地点", start["inbox"], "workshop", venues)
        for venue, _ in venues:
            for filing in ("file", "post"):
                session.action(dict(type="load"))
                session.action(dict(type="order", id="photo/" + venue))
                evening = session.action(dict(type="advance", target="shift"))
                choices = [(venue + "-" + o["id"].split("/")[-1], o["label"])
                           for o in evening["orders"]]
                receipt = [e for e in evening["inbox"] if e.get("photo") == "receipt"]
                record(venue, evening, "核对桌送来了回执", receipt, venue, choices)
                session.action(dict(type="order", id="photo/" + filing))
                end = session.action(dict(type="advance", target="shift"))
                mail = [e for e in end["inbox"] if e["day"] == end["day"]]
                record(venue + "-" + filing, end, end["outcome"]["text"], mail, venue,
                       [(venue, "回到昨晚，换一种处理"), ("start", "回到早晨，重选地点")])

    path.write_text("const photoReplay = " + json.dumps(pages, ensure_ascii=False, indent=2)
                    + ";\n", encoding="utf-8")


if __name__ == "__main__":
    export(ROOT / "docs" / "demo" / "replay.js")
