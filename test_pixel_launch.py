import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from urllib.request import urlopen


class RelaunchTests(unittest.TestCase):
    def test_two_launchers_share_one_live_world_and_stale_port_does_not_claim_new_session(self):
        script = Path(__file__).with_name('pixel_server.py')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'manual.json'
            cmd = [sys.executable, str(script), '--save',str(path)]
            for _ in range(2):
                server = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
                try:
                    url = server.stdout.readline().strip()
                    self.assertEqual(len(json.load(urlopen(url+'api/state', timeout=4))['people']),24)
                    other = subprocess.run(cmd,capture_output=True,text=True,timeout=4,check=True)
                    self.assertIn(url, other.stdout)
                finally:
                    server.terminate()
                    server.wait(timeout=4)
                    server.stdout.close()
