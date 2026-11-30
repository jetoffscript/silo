import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from bunker.agents.http_model import ChatEndpoint
from bunker.pixel.server import Session


class PixelEndpointTests(unittest.TestCase):
    def test_model_transport_receives_only_the_deciding_residents_envelope(self):
        received = []
        class Receiver(BaseHTTPRequestHandler):
            def do_POST(self):
                packet = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                received.append(packet)
                reply = json.dumps({'choices':[{'message':{'content':'尽快投信'}}]}).encode()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(reply)
            def log_message(self, *args):
                pass
        with HTTPServer(('127.0.0.1', 0), Receiver) as server, tempfile.TemporaryDirectory() as temp:
            worker = threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            self.addCleanup(server.shutdown)
            endpoint = ChatEndpoint(f'http://127.0.0.1:{server.server_port}/v1', 'test-bunker')
            s = Session(Path(temp)/'save.json', endpoint=endpoint)
            s.action(dict(type='new',mode='campaign',seed=18))
            s.action(dict(type='letter',to='雪莉',text='我这份通告写了“不可外传的铜牌号码”？'))
            s.action(dict(type='letter',to='江柏',text='请替我转告孟兰：蓝布包放在资料室。'))
            state = s.action(dict(type='advance',target='step'))
            packets = [item for item in received if 'seed' in item]
            self.assertEqual(len(packets),1)
            prompt = str(packets[0]['messages'])
            self.assertIn('蓝布包', prompt)
            self.assertNotIn('铜牌号码', prompt)
            self.assertEqual(packets[0]['model'],'test-bunker')
            self.assertIn('API', state['inbox'][-1]['backend'])
            self.assertTrue(state['liveModel'])
            server.shutdown()
            worker.join()
