import unittest

from bunker.pixel.campaign import Campaign
from bunker.pixel import photo_after


class DateReminder(unittest.TestCase):
    def run_case(self, text):
        g = Campaign(2, opening="photo", map_version=3)
        g.act(dict(type="order", id="photo/archive"))
        g.act(dict(type="advance", target="shift"))
        g.act(dict(type="order", id="photo/post"))
        state = g.act(dict(type="advance", target="step"))
        self.assertEqual(state["time"], "10:15")
        if text:
            g.act(dict(type="notice", postedAt="下层换班板", text=text))
        g.act(dict(type="advance", target="shift"))
        return g

    def test_local_notice_can_prompt_a_real_witness_enquiry(self):
        g = self.run_case("请留意回执缺了拍摄年月")
        requests = [e for e in g.data["log"] if e.get("photo")=="enquiry" and e["from"]=="季师傅"]
        self.assertEqual(len(requests), 1)
        request = requests[0]
        self.assertEqual(request["to"], "档案值班员")
        self.assertIn("年月", request["text"])
        response = next(e for e in g.data["log"] if e.get("replyTo") == request["id"])
        self.assertIn("背号", response["text"])
        self.assertIn("不能确认拍摄年月", response["text"])
        person = g.people["季师傅"]
        person["concern"] = 0
        self.assertEqual(photo_after.intention(g, "季师傅", photo_after.evidence(g, "季师傅")), photo_after.WORK)

    def test_unrelated_post_does_not_trigger_date_enquiries(self):
        for text in (None, "请留意水渠缺了排班日期", "回执上已经填了拍摄年月", "回执并没有缺少拍摄年月",
                     "如果回执缺了拍摄年月，再来写信确认。", "回执缺了拍摄年月吗？"):
            g = self.run_case(text)
            self.assertFalse(any(e.get("photo")=="enquiry" and e["from"]=="季师傅" for e in g.data["log"]))

    def test_reply_knows_only_observed_or_delivered_evidence(self):
        from bunker.pixel.photo import testimony
        g = self.run_case("请留意回执缺了拍摄年月")
        line, source = testimony(g, "季师傅", "怎么确认拍摄年月？")
        self.assertIn("档案值班员回信", line)
        self.assertTrue(source)
        line, source = testimony(g, "柏宁", "看过补充通告吗？")
        self.assertIsNone(source)
        self.assertIn("还没读到", line)
