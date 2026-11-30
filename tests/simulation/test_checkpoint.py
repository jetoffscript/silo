import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout

from bunker.simulation.checkpoint import restore, save
from bunker.cli import Game, play
from bunker.simulation.world import READER, SHIRLEY


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "交班.json"
        self.first_log = io.StringIO()
        self.choices = iter(("追问市长", "先不回", "告诉市长"))

        def respond(messages):
            if "可选行动" in messages[-1]["content"]:
                return next(self.choices)
            return "收到。"

        self.game = Game(respond, self.first_log)
        self.game.turn("给雪莉：是我亲耳听到的；给农场值班员：同意张贴。")
        while self.game.minutes < 7:
            self.game.wait()
        self.game.turn("给雪莉：先回去值班。")
        self.game.wait()

    def test_fork_retains_private_views_and_retry_due_time(self):
        save(self.game, self.file)
        restored = Game(self.game.respond, io.StringIO())
        restore(restored, self.file)
        self.assertEqual(restored.clock(), self.game.clock())
        self.assertEqual(restored.mayor_mail, self.game.mayor_mail)
        for name, p in self.game.world.people.items():
            self.assertEqual(restored.world.people[name], p)
        restored.wait()
        restored.wait()
        self.assertFalse(any(m["from"] == READER for m in restored.mayor_mail))
        restored.wait()
        self.assertEqual(restored.mayor_mail[-1]["from"], READER)
        self.assertEqual(restored.world.people[SHIRLEY], self.game.world.people[SHIRLEY])
        self.assertFalse(any(m["from"] == READER for m in self.game.mayor_mail))

    def test_unsupported_checkpoint_does_not_touch_game(self):
        self.file.write_text('{"version": 999}')
        with self.assertRaisesRegex(ValueError, "版本"):
            restore(self.game, self.file)
        self.assertEqual(self.game.minutes, 9)

    def test_saving_at_prompt_does_not_advance_and_reopens(self):
        with patch("builtins.input", side_effect=["存档", "q"]), redirect_stdout(io.StringIO()):
            play(self.game, save_path=self.file)
        self.assertEqual(json.loads(self.file.read_text())["minutes"], 9)

    def test_in_memory_checkpoint_is_detached_and_restores_a_pending_question(self):
        from bunker.simulation.checkpoint import snapshot,restore_data
        original=snapshot(self.game)
        restored=Game(lambda _: "收到。",io.StringIO())
        restore_data(restored,original)
        self.game.deliver_mayor_letter("雪莉","后来的蓝色信")
        self.assertEqual(restored.pending_reader_inquiry,self.game.pending_reader_inquiry)
        self.assertNotIn("后来的蓝色信",str(original))
