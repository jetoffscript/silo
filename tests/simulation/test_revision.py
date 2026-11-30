import io
import json
import unittest
from bunker.paths import ROOT

from bunker.simulation.checkpoint import restore, restore_data, snapshot
from bunker.simulation.game import Game

ARCHIVE = ROOT / "examples/正式改签/收到改签询问.save.json"
AMEND = "改签：签发一班更正单"
RETAIN = "改签：保留原三班"


class RevisionTests(unittest.TestCase):
    def test_official_choice_delivers_locally_and_third_shift_remains_a_choice(self):
        for command in (AMEND, RETAIN):
            def choose(messages):
                who, view = messages[0]["content"], json.loads(messages[-1]["content"])
                options = view["可选行动"]
                if "第三班点名" in who:
                    return "到联班岗位" if "你是阿岚，" in who else "返回原岗"
                if "第三班前核实" in who and "你是阿岚，" in who:
                    return "私询陈冬"
                return options[-1]

            g = Game(choose,io.StringIO())
            restore(g,ARCHIVE)
            g.decision_seed = None
            second = g.night.attendance.copy()
            self.assertIn(command,g.suggest_options())
            g.turn(command)
            while g.clock() != "第 3 天 07:45":
                g.wait()
            b=Game(choose,io.StringIO())
            restore_data(b,snapshot(g))
            while g.clock() != "第 3 天 08:00":
                g.wait()
                b.wait()
            self.assertEqual(snapshot(b),snapshot(g))
            self.assertEqual(g.night.attendance,second)
            self.assertEqual(g.revision.attendance["阿岚"],"到联班岗位")
            self.assertEqual(len(g.revision.attendance),len(g.term.crew))
            self.assertEqual(set(g.revision.delivered),set(g.term.crew) if command==AMEND else set())
            rows=list(map(json.loads,g.log.getvalue().splitlines()))
            asks=[r for r in rows if r.get("source")=="第三班前询问"]
            self.assertEqual([(r["sender"],r["recipient"]) for r in asks],[("阿岚","陈冬")])
            self.assertIn("第三班点名册",g.mayor_mail[-1]["text"])
            with self.assertRaises(ValueError):
                g.turn(command)

    def test_a_freeform_letter_with_the_same_words_is_not_an_official_copy(self):
        from bunker.simulation.revision import COPY
        g=Game(lambda _: "收到。",io.StringIO())
        restore(g,ARCHIVE)
        g.decision_seed=None
        g.turn("给陈冬："+COPY)
        g.turn(RETAIN)
        other=Game(g.respond,io.StringIO())
        restore_data(other,snapshot(g))
        self.assertFalse(other.revision.delivered)

    def test_terminal_confirms_retention_without_sending_a_document(self):
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from bunker.cli import play
        g=Game(None,io.StringIO())
        restore(g,ARCHIVE)
        output=io.StringIO()
        with redirect_stdout(output), patch("builtins.input",side_effect=[RETAIN,"复盘","q"]):
            play(g)
        self.assertEqual(output.getvalue().count("排班登记　改签：保留原三班"),2)
