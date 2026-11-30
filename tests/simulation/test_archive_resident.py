import io
import json
from pathlib import Path
import tempfile
import unittest

from bunker.cli import Game
from bunker.simulation.world import DEFAULT_PROFILES


class ArchiveResidentTests(unittest.TestCase):
    def test_legacy_profiles_gain_an_archivist_without_receiving_old_mail(self):
        profiles = json.loads(DEFAULT_PROFILES.read_text())
        profiles.pop("档案值班员", None)
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "legacy.json"
            p.write_text(json.dumps(profiles, ensure_ascii=False))
            log = io.StringIO()
            game = Game(lambda _: "收到了。", log, p)
            game.turn("给雪莉：私下的蓝钥匙。")
            game.turn("给档案值班员：请核对档案。")
            events = list(map(json.loads, log.getvalue().splitlines()))
            view = next(e for e in events if e["event"] == "model_input" and e["resident"] == "档案值班员")
            self.assertNotIn("蓝钥匙", str(view))
            self.assertIn("上层", str(view))
            self.assertIn("请核对档案", str(view))
