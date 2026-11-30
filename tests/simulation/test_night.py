import io
import json
import unittest
from bunker.paths import ROOT

from bunker.simulation.checkpoint import restore, restore_data, snapshot
from bunker.simulation.game import Game
from bunker.simulation.term import ONE, THREE

ARCHIVE = ROOT / "examples/排班期限/排班前.save.json"


def model(messages):
    options = json.loads(messages[-1]["content"])["可选行动"]
    who = messages[0]["content"].split("，")[0]
    if "等交接完再办" in options:
        return {"你是阿岚": "就近找空档", "你是雪莉": "夜里再核实"}.get(who, "暂不联系")
    if who == "你是阿岚" and "私询陈冬" in options:
        return "私询陈冬"
    if who == "你是雪莉" and "夜里再核实" in options:
        return "夜里再核实"
    if "按手头记录回复" in options:
        return "按手头记录回复"
    if "暂不联系" in options:
        return "暂不联系"
    if "返回原岗" in options:
        return "返回原岗" if "只试行一班" in json.loads(messages[-1]["content"])["工作"] else "到联班岗位"
    return options[-1]


class NightTest(unittest.TestCase):
    def test_silent_mayor_private_delivery_resume_and_roll(self):
        for command in (ONE, THREE):
            with self.subTest(command=command):
                tape = io.StringIO()
                g = Game(model, tape)
                restore(g, ARCHIVE)
                g.decision_seed = None
                g.turn(command)
                while not g.term.closed:
                    g.wait()
                while not g.night.waiting:
                    self.assertFalse(g.night.done)
                    g.wait()
                b = Game(model, io.StringIO())
                restore_data(b, snapshot(g))
                while not g.night.done:
                    g.wait()
                    b.wait()
                self.assertEqual(snapshot(g), snapshot(b))
                self.assertEqual(g.clock(), "第 3 天 06:00")
                events = list(map(json.loads, tape.getvalue().splitlines()))
                thread = [(e["sender"], e["recipient"]) for e in events if e.get("source") in ("夜班核实", "夜班答复")]
                self.assertEqual(thread, [("阿岚", "陈冬"), ("陈冬", "阿岚")])
                self.assertEqual(set(g.night.attendance), set(g.term.crew))
                self.assertEqual(set(g.night.attendance.values()), {"返回原岗" if command == ONE else "到联班岗位"})
                self.assertEqual(g.mayor_mail[-1]["time"], g.clock())
                self.assertNotIn("陈冬", g.mayor_mail[-1]["text"])
                self.assertEqual([e["command"] for e in events if e["event"] == "command"], [command])
                self.assertTrue(any(e.get("occasion") == "夜间复核" and e["resident"] == "雪莉" for e in events))
                receipts = list(g.mayor_mail)
                g.wait()
                self.assertEqual(receipts, g.mayor_mail)

    def test_terminal_can_wait_in_silence_until_dawn(self):
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from bunker.cli import play

        g = Game(model, io.StringIO())
        restore(g, ARCHIVE)
        g.decision_seed = None
        out = io.StringIO()
        entries = [ONE, "下一项日程", "下一项日程", "日程", "等到天亮", "收件箱", "q"]
        with patch("builtins.input", side_effect=entries), redirect_stdout(out):
            play(g)
        self.assertTrue(g.night.done)
        self.assertIn("第 3 天 06:00", out.getvalue())
        self.assertNotIn("私询陈冬", out.getvalue())

    def test_attendance_choices_and_missing_confirmation(self):
        for command in (ONE, THREE):
            g = Game(model, io.StringIO())
            restore(g, ARCHIVE)
            g.decision_seed = None
            g.turn(command)
            while not g.term.closed:
                g.wait()
            def invalid(messages):
                choices = json.loads(messages[-1]["content"])["可选行动"]
                if "返回原岗" in choices:
                    self.assertIn("到联班岗位", choices)
                    return "无法判断"
                return model(messages)
            g.respond = invalid
            before = {n: g.world.people[n].location for n in g.term.crew}
            while not g.night.attendance:
                g.wait()
            self.assertEqual(set(g.night.attendance.values()), {"暂未签到"})
            self.assertEqual(before, {n: g.world.people[n].location for n in g.term.crew})

    def test_reply_can_relay_an_agreement_learned_overnight(self):
        log = io.StringIO()
        g = Game(model, log)
        restore(g, ARCHIVE)
        g.decision_seed = None
        g.turn(THREE)
        g.term.sources = {"雪莉": ["雪莉"]}
        g.night.waiting = {"阿岚": "雪莉"}
        g.night.answer(g)
        g.night.waiting = {"季师傅": "阿岚"}
        g.night.answer(g)
        message = json.loads(log.getvalue().splitlines()[-1])
        self.assertIn("雪莉", message["text"])
        self.assertIn("原约定是试行一班", message["text"])

    def test_exact_destination_is_counted_only_for_its_owner(self):
        g = Game(lambda _: "中层水渠", io.StringIO())
        opts = ["到联班岗位", "返回原岗", "休息未到岗", "暂未签到"]
        for name, expected in (("林禾", "返回原岗"), ("阿岚", "暂未签到")):
            action, valid, _ = g.civic_decision(name, "第二班点名", "去哪里", opts, opts[-1])
            self.assertEqual((action, valid), (expected, name == "林禾"))

    def test_checkpoint_keeps_archived_roll_and_dawn_mail_consistent(self):
        from copy import deepcopy

        g = Game(model, io.StringIO())
        restore(g, ARCHIVE)
        g.decision_seed = None
        g.turn(THREE)
        while not g.night.attendance:
            g.wait()
        saved = snapshot(g)
        other = Game(model, io.StringIO())
        restore_data(other, deepcopy(saved))
        bad = deepcopy(saved)
        bad["night"]["attendance"]["雪莉"] = "休息未到岗"
        with self.assertRaises(ValueError):
            restore_data(other, bad)
        while not g.night.done:
            g.wait()
            other.wait()
        self.assertEqual(snapshot(g), snapshot(other))
        dawn = snapshot(other)
        dawn["mayor_mail"].pop()
        with self.assertRaises(ValueError):
            restore_data(other, dawn)
