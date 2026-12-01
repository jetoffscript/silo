"""At an incoming record request, compare waiting, asking the source and physically mailing a copy."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker.pixel.server import Session, write_checkpoint


def run(evening, output):
    output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as temp:
        slot = Path(temp) / "slot.json"
        write_checkpoint(slot, json.loads(evening.read_bytes()))
        session = Session(slot, offline=True)
        session.action(dict(type="perspective", value="mayor"))
        state = session.action(dict(type="load"))
        while not state["outcome"] and not any(o["id"].startswith("photo/send/") for o in state["orders"]):
            state = session.action(dict(type="advance", target="step"))
        option = next(o for o in state["orders"] if o["id"].startswith("photo/send/"))
        request = next(e for e in state["inbox"] if e["id"] == option["id"].split("/")[-1])
        session.action(dict(type="save"))
        saved = slot.read_bytes()
        (output / "common.json").write_bytes(saved)
        print("共同存档", state["time"], request["from"], hashlib.sha256(saved).hexdigest())
        for branch in ("wait", "ask", "copy"):
            state = session.action(dict(type="load"))
            assert session.dump() == json.loads(saved)
            start = len(session.world.data["log"])
            if branch == "ask":
                session.action(dict(type="letter", to=request["from"], replyTo=request["id"], text="你是听谁说的？"))
            if branch == "copy":
                session.action(dict(type="order", id=option["id"]))
            end = session.action(dict(type="advance", target="shift"))
            rows = session.world.data["log"]
            with (output / (branch + ".jsonl")).open("w", encoding="utf-8") as log:
                for event in rows:
                    print(json.dumps(event, ensure_ascii=False), file=log)
            print(branch, end["outcome"]["text"])
            for e in rows[start:]:
                print(e["time"], e["from"], e["to"], e["text"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evening", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.evening, args.output)
