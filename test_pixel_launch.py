import json
from pathlib import Path
import socket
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
            previous_url = None
            for _ in range(2):
                server = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
                try:
                    url = server.stdout.readline().strip()
                    if previous_url is not None:
                        self.assertEqual(url, previous_url)
                    previous_url = url
                    self.assertEqual(len(json.load(urlopen(url+'api/state', timeout=4))['people']),24)
                    other = subprocess.run(cmd,capture_output=True,text=True,timeout=4,check=True)
                    self.assertIn(url, other.stdout)
                finally:
                    server.terminate()
                    server.wait(timeout=4)
                    server.stdout.close()

    def test_relaunch_finds_another_port_if_the_old_address_is_occupied(self):
        with tempfile.TemporaryDirectory() as folder, socket.socket() as busy:
            busy.bind(('127.0.0.1', 0))
            busy.listen(1)
            port = busy.getsockname()[1]
            path = Path(folder) / 'manual.json'
            path.with_name('manual.json.server').write_text(str(port))
            server = subprocess.Popen([sys.executable, str(Path(__file__).with_name('pixel_server.py')),
                                       '--save', str(path)], stdout=subprocess.PIPE, text=True)
            try:
                url = server.stdout.readline().strip()
                self.assertNotEqual(url, f'http://127.0.0.1:{port}/')
                self.assertIn('people', json.load(urlopen(url + 'api/state', timeout=4)))
            finally:
                server.terminate()
                server.wait(timeout=4)
                server.stdout.close()

    def test_offline_launcher_offers_ten_playable_days_without_importing_model_libraries(self):
        import urllib.request
        with tempfile.TemporaryDirectory() as folder:
            cmd = [sys.executable, str(Path(__file__).with_name('pixel_server.py')),
                   '--offline', '--save', str(Path(folder)/'manual.json')]
            server = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
            try:
                url = server.stdout.readline().strip()
                self.assertTrue(url.startswith('http://127.0.0.1:'))
                state = json.load(urlopen(url+'api/state', timeout=4))
                self.assertEqual(state['mode'], 'campaign')
                self.assertFalse(state['liveModel'])
                while not state['outcome']:
                    request = urllib.request.Request(url+'api/action', data=b'{"type":"advance","target":"day"}',
                                                     headers={'Content-Type':'application/json'})
                    state = json.load(urlopen(request, timeout=8))
                self.assertEqual(state['day'],10)
            finally:
                server.terminate()
                server.wait(timeout=4)
                server.stdout.close()
