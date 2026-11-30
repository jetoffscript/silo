import io
import json
from pathlib import Path
import tempfile
import unittest

from bunker.cli import Game
from bunker.simulation.world import DEFAULT_PROFILES, READER, SHIRLEY


class ResidentPrioritiesTests(unittest.TestCase):
    def test_reader_work_priority_is_confined_to_his_own_view(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "residents.json"
            profile = json.loads(DEFAULT_PROFILES.read_text())
            profile[READER]["工作侧重"] = "希望交班档案经得起复核。"
            path.write_text(json.dumps(profile, ensure_ascii=False))
            stream = io.StringIO()
            game = Game(lambda _: "先不回", stream, path)
            game.turn("给雪莉：中午好。")
            game.reader_action("来信正文")
            emit = [json.loads(l) for l in stream.getvalue().splitlines()]
            (reader,) = [e for e in emit if e["event"] == "action_input" and e["resident"] == READER]
            (shirley,) = [e for e in emit if e["event"] == "model_input" and e["resident"] == SHIRLEY]
            self.assertIn("希望交班档案经得起复核。", str(reader["messages"]))
            self.assertNotIn("交班档案", str(shirley["messages"]))
            self.assertEqual(json.loads(reader["messages"][1]["content"])["可选行动"], ["私下回信", "先不回", "告诉市长"])
