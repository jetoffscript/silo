import unittest

from bunker.pixel.campaign import Campaign


class PhotoForwarding(unittest.TestCase):
    def test_mid_quarter_delegation_is_delivered_before_next_decision(self):
        g = Campaign(2, opening="photo", map_version=3)
        g.act(dict(type="order", id="photo/archive"))
        g.act(dict(type="advance",target="shift"))
        g.act(dict(type="order",id="photo/post"))
        self.assertEqual(g.act(dict(type="advance",target="step"))["time"],"10:15")
        g.act(dict(type="letter",to="陈冬", text="请替我转告季师傅：收到来信后核实日期。"))
        task = g.data["delegations"][-1]
        self.assertGreater(task["due"], 1440 + 10*60 + 15)
        saved = g.dump()
        g.act(dict(type="advance",target="shift"))
        self.assertEqual(task["status"],"sent")
        delivery = g.data["log"][int(task["delivery"][1:])-1]
        self.assertEqual(delivery["to"], "季师傅")
        second = Campaign.restore(saved)
        while not second.data["outcome"]:
            second.act(dict(type="advance",target="step"))
        self.assertEqual(second.dump(),g.dump())
