import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bunker import cli as silo
from bunker.simulation.checkpoint import save
from bunker.simulation.game import Game


class SessionSeedTests(unittest.TestCase):
    def start(self, folder, *args):
        with patch("bunker.cli.load_responder", return_value=lambda _: "收到。"), patch(
            "sys.argv", ["silo", "--log-dir", str(folder), *args]
        ), patch("bunker.cli.play"), redirect_stdout(io.StringIO()):
            self.assertEqual(silo.main(), 0)
        latest = max(folder.glob("*.jsonl"), key=lambda f: f.stat().st_mtime_ns)
        return json.loads(latest.read_text().splitlines()[0])["decision_seed"]

    def test_seed_is_logged_and_a_saved_seed_is_kept_unless_explicitly_overridden(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            checkpoint = root / "工作台.json"
            save(Game(lambda _: "", io.StringIO(), decision_seed=42), checkpoint)
            self.assertEqual(self.start(root, "--load", str(checkpoint)), 42)
            self.assertEqual(self.start(root, "--load", str(checkpoint), "--decision-seed", "18"), 18)
            with patch("secrets.randbits", return_value=881):
                self.assertEqual(self.start(root, "--sample"), 881)

    def test_startup_identifies_local_inference_before_loading_the_weights(self):
        output = io.StringIO()

        def load():
            self.assertIn("本机加载 Qwen2.5-1.5B-Instruct-4bit", output.getvalue())
            return lambda _: "收到。"

        with TemporaryDirectory() as name, redirect_stdout(output), patch(
            "bunker.cli.load_responder", load
        ), patch("sys.argv", ["silo", "--log-dir", name]), patch("bunker.cli.play"):
            self.assertEqual(silo.main(), 0)
