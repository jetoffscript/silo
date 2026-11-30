"""Replay both hearing rooms from one manual slot; retain unfiltered world records."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker.pixel.server import Session


def compare(folder, seed):
    folder.mkdir(parents=True, exist_ok=False)
    slot = folder / "morning.json"
    session = Session(slot, offline=True)
    session.action(dict(type="new", mode="campaign", opening="photo", seed=seed))
    session.action(dict(type="save"))
    print("08:00 存档 SHA-256", hashlib.sha256(slot.read_bytes()).hexdigest())
    for room in ("archive", "canteen"):
        session.action(dict(type="load"))
        assert session.world.dump() == json.loads(slot.read_text())["world"]
        session.action(dict(type="order", id="photo/" + room))
        state = session.action(dict(type="advance", target="shift"))
        events = session.world.data["log"]
        with (folder / (room + ".jsonl")).open("w", encoding="utf-8") as out:
            for e in events:
                print(json.dumps(e, ensure_ascii=False), file=out)
        print(room)
        for e in events:
            if e.get("photo") in (
                "heard",
                "talk",
                "seen",
                "copy",
                "departure",
                "signed",
                "receipt",
            ):
                print(e["id"], e["time"], e["from"], e["to"], e["text"])
        assert state["inbox"][-1]["photo"] == "receipt"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=2)
    args = parser.parse_args()
    compare(args.output, args.seed)
