"""Compare the signed receipt's two destinations, replaying one evening slot."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker.pixel.server import Session, write_checkpoint


def compare(folder, morning):
    folder.mkdir(parents=True, exist_ok=False)
    slot = folder / "evening.json"
    session = Session(slot, offline=True)
    write_checkpoint(slot, json.loads(morning.read_text()))
    session.action(dict(type="load"))
    session.action(dict(type="order", id="photo/archive"))
    state = session.action(dict(type="advance", target="shift"))
    assert state["inbox"][-1]["photo"] == "receipt"
    session.action(dict(type="save"))
    saved = slot.read_bytes()
    print("共同存档", hashlib.sha256(saved).hexdigest(), state["inbox"][-1]["text"])
    for choice in ("post", "file"):
        session.action(dict(type="load"))
        assert session.world.dump() == json.loads(saved)["world"]
        session.action(dict(type="order", id="photo/" + choice))
        state = session.action(dict(type="advance", target="shift"))
        assert (state["day"], state["time"]) == (2, "18:00") and state["outcome"]
        with (folder / (choice + ".jsonl")).open("x", encoding="utf-8") as f:
            for e in session.world.data["log"]:
                print(json.dumps(e, ensure_ascii=False), file=f)
        print(choice)
        for e in session.world.data["log"]:
            if e["day"] == 2:
                print(e["time"], e.get("photo"), e["from"], e["to"], e["text"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("morning", type=Path)
    a = p.parse_args()
    compare(a.output, a.morning)
