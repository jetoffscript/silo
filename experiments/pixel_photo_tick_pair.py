"""Replay the same published receipt one mayor-visible step at a time and in one shift."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pixel_server import Session, write_checkpoint


def compare(evening, output):
    output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as scratch:
        slot = Path(scratch) / "published.json"
        write_checkpoint(slot, json.loads(evening.read_text()))
        game = Session(slot, offline=True)
        game.action(dict(type="perspective", value="mayor"))
        game.action(dict(type="load"))
        game.action(dict(type="order", id="photo/post"))
        game.action(dict(type="save"))
        common = slot.read_bytes()
        (output / "published.json").write_bytes(common)
        print("共同存档 SHA-256", hashlib.sha256(common).hexdigest())
        results = []
        for mode in ("step", "shift"):
            state = game.action(dict(type="load"))
            assert game.world.dump() == json.loads(common)["world"]
            first = len(game.world.data["log"])
            stops = []
            while not state["outcome"]:
                seen = {row["id"] for row in state["events"]}
                state = game.action(dict(type="advance", target=mode))
                visible = [row["id"] for row in state["events"] if row["id"] not in seen]
                stops.append(dict(day=state["day"], time=state["time"], visible=visible,
                                  canAct=not bool(state["outcome"])))
            events = game.world.data["log"][first:]
            with (output / (mode + ".jsonl")).open("w", encoding="utf-8") as log:
                for row in events:
                    print(json.dumps(row, ensure_ascii=False), file=log)
            (output / (mode + "-stops.json")).write_text(json.dumps(stops, ensure_ascii=False, indent=2))
            results.append(game.dump())
            print(mode, stops)
        assert results[0] == results[1], "World or rewind snapshot diverged"
        print("两局完整世界、回溯存档及日志一致。")
        for row in events:
            if row.get("photo") in ("receipt_read", "receipt_relay", "enquiry"):
                print(row["time"], row["photo"], row["from"], row["to"], row.get("place", ""), row["text"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evening", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    compare(args.evening, args.output)
