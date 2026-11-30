import io
import unittest
from bunker.simulation.game import Game
from bunker.simulation.checkpoint import restore_data, snapshot


class PersonalPlansTest(unittest.TestCase):
    def test_private_cross_day_plan_survives_reload(self):
        replies = iter(["明早八点", "农场值班员", "水渠记录两次不一致，你明早能和我核对吗？"])
        g = Game(
            lambda _: next(replies),
            io.StringIO(),
            personal_plans=True,
            free_contact=True,
            decision_priorities=False,
        )
        g.world.people["林禾"].observations.append("水渠记录两次不一致")
        g.plans.form(g, "林禾")
        h = Game(lambda _: "寄出", io.StringIO(), decision_priorities=False)
        restore_data(h, snapshot(g))
        note = h.plans.pending["林禾"]
        self.assertTrue(h.clock(note["due"]).endswith("08:00"))
        self.assertFalse(h.contact.letters)
        h.minutes = note["due"]
        h.plans.step(h)
        h.plans.step(h)
        self.assertEqual(
            [(m["sender"], m["recipient"], m["text"]) for m in h.contact.letters],
            [("林禾", "农场值班员", "水渠记录两次不一致，你明早能和我核对吗？")],
        )

    def test_game_tick_rechecks_before_sending_and_replays(self):
        from bunker.tools.reenact import reenact
        from bunker.tools.replay import read_events
        from bunker.tools.audit import verify

        answers = iter(["一小时后", "农场值班员", "请核对两份水渠记录。", "一小时后", "放弃"])
        log = io.StringIO()
        g = Game(
            lambda _: next(answers), log, personal_plans=True, free_contact=True, decision_priorities=False
        )
        # Start one minute before this resident's daily opportunity with a local observation.
        g.minutes = list(g.world.people).index("林禾") - 1
        g.world.people["林禾"].observations.append("两份水渠记录不一致。")
        g.record_start("测试", "1", resumed_from="测试快照")
        g.wait()
        self.assertIn("林禾", g.plans.pending)
        rows = list(read_events(io.StringIO(log.getvalue())))
        replayed, _ = reenact(rows)
        self.assertEqual(snapshot(replayed), snapshot(g))
        self.assertFalse(verify(rows).errors)
        for expected in (True, False):
            g.minutes = g.plans.pending["林禾"]["due"]
            g.plans.step(g)
            self.assertEqual("林禾" in g.plans.pending, expected)
        self.assertFalse(g.contact.letters)

    def test_unlisted_contact_creates_no_draft(self):
        replies = iter(["明早八点", "不在地堡的陌生人"])
        g = Game(
            lambda _: next(replies),
            io.StringIO(),
            personal_plans=True,
            free_contact=True,
            decision_priorities=False,
        )
        g.world.people["林禾"].observations.append("有一件事情要核实。")
        g.plans.form(g, "林禾")
        self.assertFalse(g.plans.pending)
        self.assertFalse(g.contact.letters)

    def test_named_contact_needs_a_single_unambiguous_address(self):
        from bunker.simulation.personal_plans import plan_contact

        options = ["林禾", "雪莉", "暂不安排"]
        self.assertEqual(plan_contact("与林禾联系", options), "林禾")
        for phrase in ["与林禾或雪莉联系", "联系林禾的朋友", "我不想联系林禾"]:
            self.assertNotIn(plan_contact(phrase, options), options)
