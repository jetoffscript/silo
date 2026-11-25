"""Local browser game launcher. One serialized world per process."""
import argparse
import fcntl
import time
from copy import deepcopy
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import threading
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
import webbrowser

from inference import load_responder
from pixel_game import ROOT, Shift, ROSTER
from pixel_perspective import mayor_view
from pixel_mail import compose
from pixel_campaign import Campaign


class StaleWindow(ValueError):
    pass


class Residents:
    """Keep MLX loading and generation on a single worker thread."""
    def __init__(self):
        from concurrent.futures import ThreadPoolExecutor
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.model = None

    def generate(self, messages, seed=None):
        if self.model is None:
            self.model = load_responder()
        return self.model(messages) if seed is None else self.model.sample_action(messages, seed)

    def __call__(self, messages):
        return self.worker.submit(self.generate, messages).result()

    def sample_action(self, messages, seed):
        return self.worker.submit(self.generate, messages, seed).result()

    def delegation_choice(self, messages, seed):
        return self.sample_action(messages, seed)

    def private_reply(self, name, letter, context):
        return compose(self, name, letter, context)


def write_checkpoint(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        try:
            json.dump(data, out, ensure_ascii=False, separators=(',', ':'))
            out.flush()
            os.fsync(out.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


class Session:
    def __init__(self, path):
        self.path = path
        self.model = Residents()
        self.world = Shift(2010, self.model)
        self.rev = 0
        self.last = None
        self.perspective = "observer"
        self.lock = threading.Lock()
        self.recovery = path.with_name(path.stem + '.current.json')
        self.resumed = False
        if self.recovery.is_file():
            try:
                data = json.loads(self.recovery.read_text(encoding='utf-8'))
                self.world = self.restore(data)
                self.rev = data.get('revision', 0)
                self.last = data.get('lastRequest')
                self.perspective = data.get('perspective', 'observer')
                self.resumed = True
            except (KeyError, OSError, TypeError, ValueError, AttributeError) as error:
                print(f'自动现场无法读取，可从游戏里读取手动存档。{error}', flush=True)

    def state(self):
        snapshot = self.world.snapshot()
        if isinstance(self.world, Campaign):
            data = self.world.data
            if data['outcome'] and not data['outcome']['won']:
                board = 'takeover'
            elif data['resolution']:
                board = 'resolution'
            elif data['petition']:
                board = 'petition'
            else:
                board = 'routine'
            snapshot['environment'] = dict(water=data['water'], wilted=data['wilted'],
                                           backlog=data['backlog'], board=board, lamps=deepcopy(data['workshop']))
        else:
            snapshot['environment'] = None
        if self.perspective == 'mayor':
            snapshot = mayor_view(snapshot)
        return dict(snapshot, resumed=self.resumed, perspective=self.perspective, revision=self.rev, canLoad=self.path.is_file())

    def restore(self, data):
        if data['mode']=='shift':
            return Shift(data['world']['game']['decision_seed'],self.model,data['world'])
        result=Campaign.restore(data['world'])
        return self.attach_residents(result)

    def attach_residents(self, world):
        world.responder = self.model.private_reply
        world.decider = getattr(self.model, 'delegation_choice', None)
        return world

    def dump(self):
        return dict(mode='shift' if isinstance(self.world, Shift) else 'campaign',world=self.world.dump())

    def action(self, cmd):
        if not isinstance(cmd,dict):
            raise ValueError('操作格式无效。')
        rid=cmd.get('requestId')
        if rid and self.last == cmd:
            return self.state()
        if cmd.get('expectedRevision',self.rev)!=self.rev:
            raise StaleWindow('另一个窗口已更新，请重新读取当前世界。')
        kind=cmd.get('type')
        if kind in ('notice','letter'):
            text=cmd.get('text')
            if not isinstance(text,str) or not 1<=len(text.strip())<=2000:
                raise ValueError('请输入 1 至 2000 字。')
            if kind=='letter' and cmd.get('to') not in ROSTER:
                raise ValueError('请选择一位居民。')
        if kind=='advance' and cmd.get('target') not in ('shift','day','step'):
            raise ValueError('请选择推进目标。')
        before = deepcopy(self.dump())
        old_perspective = self.perspective
        if kind == 'perspective':
            value = cmd.get('value')
            if value not in ('observer', 'mayor'):
                raise ValueError('请选择旁听或市长视角。')
            self.perspective = value
        elif kind=='new':
            seed=cmd.get('seed')
            if seed is None or seed=='':
                seed=secrets.randbits(31)
            if type(seed)!=int or not 0<=seed<2**32:
                raise ValueError('种子须为 0 至 4294967295 的整数。')
            if cmd.get('mode')=='campaign':
                self.world = self.attach_residents(Campaign(seed, opening=cmd.get('opening', 'seed')))
            elif cmd.get('mode')=='shift':
                self.world=Shift(seed,self.model)
            else:
                raise ValueError('未知开局。')
        elif kind=='save':
            write_checkpoint(self.path, self.dump())
        elif kind=='load':
            if not self.path.is_file():
                raise ValueError('还没有存档。')
            self.world=self.restore(json.loads(self.path.read_text(encoding='utf-8')))
        elif kind in ('order','advance','letter','notice'):
            try:
                self.world.act(cmd)
            except Exception:
                self.world=self.restore(before)
                raise
        else:
            raise ValueError('未知操作。')
        if kind != 'save':
            try:
                current = dict(self.dump(), revision=self.rev + 1, lastRequest=cmd, perspective=self.perspective)
                write_checkpoint(self.recovery, current)
            except (OSError, TypeError, ValueError):
                self.world = self.restore(before)
                self.perspective = old_perspective
                raise
        self.rev+=1
        self.last=cmd
        return self.state()


def serve(port, path, launch):
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Two launcher windows must never fork the same automatic checkpoint.
    owner = path.with_name(path.name + '.server')
    with owner.open('a+',encoding='ascii') as lease:
        try:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            for _ in range(20):
                lease.seek(0)
                existing = lease.read().strip()
                if existing.isdigit() and 0 < int(existing) <= 65535:
                    url = f'http://127.0.0.1:{existing}/'
                    print(f'这个地堡已在运行：{url}', flush=True)
                    if launch:
                        webbrowser.open(url)
                    return
                time.sleep(.05)
            raise SystemExit('地堡正在启动，请稍后重试。')
        lease.seek(0)
        prior = lease.read().strip()
        preferred = int(prior) if prior.isdigit() and 1024 <= int(prior) <= 65535 else 0
        lease.seek(0)
        lease.truncate()
        lease.flush()
        _serve(port, path, launch, lease, preferred)


def _serve(port, path, launch, lease, preferred):
    session=Session(path)
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,directory=str(ROOT/'pixel_web'),**kwargs)

        def reply(self,status,data):
            body=json.dumps(data,ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if urlsplit(self.path).path=='/api/state':
                with session.lock:
                    self.reply(200,session.state())
            else:
                super().do_GET()

        def do_POST(self):
            if self.path!='/api/action':
                return self.reply(404,{'error':'未知路径'})
            origin=self.headers.get('Origin')
            host=self.headers.get('Host','')
            if host.split(':')[0] not in ('127.0.0.1','localhost') or (origin and origin!='http://'+host):
                return self.reply(403,{'error':'仅限本机游戏页面'})
            try:
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=32768:
                    raise ValueError('请求体长度无效。')
                cmd=json.loads(self.rfile.read(size))
                with session.lock:
                    state=session.action(cmd)
                    self.reply(200,state)
            except StaleWindow as e:
                self.reply(409,{'error':str(e)})
            except RuntimeError as e:
                self.log_error('%r',e)
                self.reply(503,{'error':'居民推理暂时不可用；本次操作已撤回，请稍后重试。'})
            except (ValueError,KeyError,TypeError) as e:
                self.reply(400,{'error':str(e)})
            except Exception as e:
                self.log_error('%r',e)
                self.reply(500,{'error':'操作未完成，请重试或检查终端。'})

    try:
        server = ThreadingHTTPServer(('127.0.0.1', port or preferred), Handler)
    except OSError:
        if port or not preferred:
            raise
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    url=f'http://127.0.0.1:{server.server_port}/'
    lease.seek(0)
    lease.truncate()
    lease.write(str(server.server_port))
    lease.flush()
    print(url,flush=True)
    if launch:
        webbrowser.open(url)
    server.serve_forever()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=0)
    parser.add_argument('--open',action='store_true')
    parser.add_argument('--save',type=Path,default=ROOT/'runs/pixel-game/save.json')
    args=parser.parse_args()
    serve(args.port,args.save,args.open)
