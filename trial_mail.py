"""在交接单到台时投递一封可回信的对照输入。仅用于试验和离线重演。"""
from unittest.mock import patch


def wait_with_desk_request(game, sender, recipient, point, text, *, priorities_on_delivery=False):
    people = game.world.people
    if not game.contact.enabled or sender not in people or recipient not in people or recipient == sender:
        raise ValueError("对照请求需要开启通信的两名不同居民。")
    treatment = {"priorities_on_delivery": True} if priorities_on_delivery else {}
    game.emit("trial_desk_request", sender=sender, recipient=recipient, point=point, text=text, **treatment)
    emit = game.emit
    delivered = False

    def at_event(event, **fields):
        nonlocal delivered
        seq = emit(event, **fields)
        if event == "kit_posted":
            assignment = game.pump.active.get(point)
            if (delivered or not assignment or assignment[0] != sender or
                    people[recipient].location != fields["location"] or not game.pump.kit.available(game.minutes)):
                raise ValueError("投递时发信人须已接手现场工作，收信人须在台且仍可签单。")
            # This is an external input. No model sender decision is fabricated.
            game.contact.deliver(game, sender, recipient, text, "对照试验来信", controlled=True)
            if priorities_on_delivery:
                game.decision_priorities = True
            delivered = True
        return seq

    with patch.object(game, "emit", at_event):
        game.wait()
    if not delivered:
        raise ValueError("本分钟未出现交接单，未投递对照信。")
