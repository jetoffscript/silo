import io
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from bunker.simulation.game import Game


class HttpModelTests(unittest.TestCase):
    def setUp(self):
        from bunker.agents.http_model import ChatEndpoint
        self.requests = []
        requests=self.requests
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path,body,self.headers.get("Authorization")))
                self.send_response(200)
                self.send_header("Content-Type","application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"choices":[{"message":{"content":"继续值班"}}]}).encode())
            def log_message(self,*args):
                pass
        self.server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.model=ChatEndpoint(f"http://127.0.0.1:{self.server.server_port}/v1/","local-test","仅测试密钥")

    def test_two_actual_http_requests_contain_only_the_addressed_mail(self):
        self.model.key="test-only"
        log=io.StringIO()
        game=Game(self.model,log)
        game.turn("给雪莉：蓝色水笔；给农场值班员：红色饭盒")
        self.assertEqual(len(self.requests),2)
        for i,(path,body,auth) in enumerate(self.requests):
            self.assertEqual(path,"/v1/chat/completions")
            self.assertEqual(auth,"Bearer test-only")
            self.assertEqual(body["model"],"local-test")
            self.assertEqual(body["temperature"],0)
            self.assertNotIn("seed",body)
            payload=str(body["messages"])
            self.assertIn(("蓝色水笔","红色饭盒")[i],payload)
            self.assertNotIn(("红色饭盒","蓝色水笔")[i],payload)
        self.assertNotIn("test-only",log.getvalue())

    def test_seed_is_explicit_and_prefill_is_supported_without_mutating_caller_messages(self):
        self.model.key=None
        self.model.sample_action([{"role":"user","content":"请选择"}],731)
        self.assertEqual(self.requests[-1][1]["seed"],731)
        self.assertEqual(self.requests[-1][1]["temperature"],1)
        self.assertIsNone(self.requests[-1][2])
        prefix=[{"role":"system","content":"起草来信"},{"role":"assistant","content":"我会先核实"}]
        self.model(prefix)
        self.assertEqual(prefix[-1]["role"],"assistant")
        self.assertEqual(self.requests[-1][1]["messages"][-1]["role"],"user")
        self.assertIn("我会先核实",self.requests[-1][1]["messages"][-1]["content"])
