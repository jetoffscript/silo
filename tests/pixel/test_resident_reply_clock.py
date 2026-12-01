import unittest
from bunker.pixel.campaign import Campaign


class ResidentReplyClock(unittest.TestCase):
    def test_first_free_quarter_is_a_real_intervention_before_roll(self):
        g=Campaign(3,opening="seed",profiles="varied",map_version=3)
        g.act(dict(type="letter",to="周梨",text="你平常跟哪些居民比较熟？"))
        saved=g.dump()
        state=g.act(dict(type="advance",target="step"),perspective="mayor")
        self.assertEqual((state["day"],state["time"]),(1,"08:15"))
        self.assertEqual(state["inbox"][-1]["from"],"周梨")
        self.assertTrue(any(o["id"]=="one" for o in state["orders"]))
        slow = Campaign.restore(g.dump())
        while (slow.day,slow.minute)<(1,1080):
            slow.act(dict(type="advance",target="step"),perspective="mayor")
        quick=Campaign.restore(saved)
        quick.act(dict(type="advance",target="shift"),perspective="mayor")
        self.assertEqual(slow.dump(),quick.dump())

    def test_evening_letter_does_not_pretend_the_next_day_is_today(self):
        g=Campaign(3,opening="seed",profiles="varied",map_version=3)
        g.act(dict(type="advance",target="shift"))
        g.act(dict(type="letter",to="何晓",text="今天你在哪儿？"))
        self.assertEqual(g.act(dict(type="advance",target="shift"))["day"],2)
        self.assertTrue(any(e["kind"]=="letter" and e["from"]=="何晓" and e.get("replyTo")
                            and e["day"]==1 and e["time"].startswith("18:") for e in g.data["log"]))

    def test_two_residents_finish_their_own_mail_at_different_times(self):
        g = Campaign(3, opening="seed", profiles="varied", map_version=3)
        g.act(dict(type="order",id="one"))
        g.act(dict(type="advance",target="step"))
        crew = g.data["site_crew"]
        self.assertTrue(crew)
        busy = crew[0]
        free = next(n for n,p in g.people.items() if n not in crew and p["shift"] == "" and p["energy"] >= 45)
        for name in (busy,free):
            g.act(dict(type="letter",to=name,text="最近有什么开心的小事？"))
        sent = [r for r in g.data["log"] if r["from"]=="市长" and r["text"]=="最近有什么开心的小事？"]
        state = g.act(dict(type="advance",target="step"))
        self.assertEqual(state["time"], "09:15")
        self.assertEqual([r["from"] for r in state["inbox"] if r.get("replyTo") in {e["id"] for e in sent}], [free])
        resumed = Campaign.restore(g.dump())
        view = resumed.act(dict(type="advance",target="step"))
        self.assertEqual(view["inbox"][-1]["from"], busy)
        self.assertIn(view["time"], ("09:30","09:45"))
        self.assertEqual(sum(e.get("facilityRecord",{}).get("kind")=="roll" for e in view["events"]),1)
