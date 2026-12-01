import unittest
from bunker.pixel.campaign import Campaign


class PrivateReceiptCopy(unittest.TestCase):
    def requester(self):
        g = Campaign(2, opening="photo", map_version=3)
        g.act(dict(type="order", id="photo/archive"))
        g.act(dict(type="advance", target="shift"))
        g.act(dict(type="order", id="photo/post"))
        first = g.act(dict(type="advance", target="step"))
        self.assertFalse(any(o["id"].startswith("photo/send/") for o in first["orders"]))
        second = g.act(dict(type="advance", target="step"))
        self.assertEqual((second["time"], second["inbox"][-1]["from"]), ("16:30", "柏宁"))
        return g, second

    def test_actual_attachment_gives_only_the_recipient_new_evidence(self):
        g, state = self.requester()
        request = state["inbox"][-1]
        opt = next(o for o in state["orders"] if o["id"].startswith("photo/send/"))
        sent = g.act(dict(type="order", id=opt["id"]))
        attachment = sent["events"][-1]
        self.assertEqual((attachment["replyTo"], attachment["to"]), (request["id"], "柏宁"))
        self.assertNotIn(opt, sent["orders"])
        copy_save = g.dump()
        g.act(dict(type="advance", target="shift"))
        replay = Campaign.restore(copy_save)
        while not replay.data["outcome"]:
            replay.act(dict(type="advance", target="step"))
        self.assertEqual(g.dump(), replay.dump())
        readers = [e for e in g.data["log"] if e.get("photo") == "copy_read"]
        self.assertEqual([(e["from"], e["time"], e["because"]) for e in readers],
                         [("柏宁", "16:45", attachment["id"])])
        self.assertTrue(any(e["from"] == "柏宁" and e.get("because") == readers[0]["id"]
                            and e["to"] == "市长" for e in g.data["log"]))
        self.assertEqual(g.data["photo"]["assessments"]["柏宁"]["source"], readers[0]["id"])

    def test_asking_for_source_returns_the_meal_conversation(self):
        g, state = self.requester()
        reply = g.act(dict(type="letter", to="柏宁", replyTo=state["inbox"][-1]["id"], text="你是听谁说的？"))
        self.assertIn("苏牧", reply["inbox"][-1]["text"])
        self.assertNotIn("copy_read", [e.get("photo") for e in g.data["log"]])

    def test_answers_distinguish_hearsay_received_opened_and_seen(self):
        g, state = self.requester()
        def ask(text):
            return g.act(dict(type="letter", to="柏宁", text=text))["inbox"][-1]
        unseen = ask("你亲自看见过照片原件吗？")
        self.assertIn("苏牧", unseen["text"])
        self.assertIn("没亲眼见过", unseen["text"])
        self.assertIn("还没收到", ask("你收到我寄的回执副本了吗？")["text"])
        attachment = g.act(dict(type="order", id=state["orders"][0]["id"]))["events"][-1]
        waiting = ask("你收到我寄的回执副本了吗？")
        self.assertEqual(waiting["because"], attachment["id"])
        self.assertIn("还没拆", waiting["text"])
        g.act(dict(type="advance", target="step"))
        self.assertIn("读过", ask("你收到我寄的回执副本了吗？")["text"])
        teller = ask("最早是谁告诉你旧照片的事？")
        self.assertIn("苏牧", teller["text"])
        self.assertEqual(g.data["log"][int(teller["because"][1:])-1]["photo"], "receipt_relay")
        self.assertIn("没亲眼见过", ask("你亲自看见过照片原件吗？")["text"])

    def test_eyewitness_answers_peer_after_reading_a_date_reminder_and_copy(self):
        g = Campaign(7, opening="photo", map_version=3)
        g.act(dict(type="order", id="photo/archive"))
        g.act(dict(type="advance", target="shift"))
        g.act(dict(type="order", id="photo/file"))
        g.act(dict(type="notice", postedAt="下层换班板", text="请留意回执缺了拍摄年月"))
        while not g.data["outcome"]:
            state = g.act(dict(type="advance", target="step"))
            for option in state["orders"]:
                if option["id"].startswith("photo/send/"):
                    g.act(dict(type="order", id=option["id"]))
        letters = [e for e in g.data["log"] if e.get("photo") == "peer_answer"
                   and e["from"] == "雪莉" and e["to"] == "何晓"]
        self.assertEqual(len(letters), 1)
        self.assertIn("亲眼看过原件", letters[0]["text"])
        source = g.data["log"][int(letters[0]["because"][1:]) - 1]
        self.assertEqual(source["photo"], "seen")
