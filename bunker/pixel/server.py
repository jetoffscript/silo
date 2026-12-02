"""Local browser game launcher. One serialized world per process."""
import argparse
import base64
import zlib
import fcntl
from importlib.util import find_spec
import time
from copy import deepcopy
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import threading
from tempfile import NamedTemporaryFile
from urllib.parse import parse_qs, urlsplit
import webbrowser

from bunker.agents.http_model import ChatEndpoint
from bunker.agents.inference import load_responder
from bunker.pixel.game import ROOT, Shift, ROSTER
from bunker.pixel import jobs as pixel_jobs
from bunker.pixel.facilities import facility_records
from bunker.pixel.space import MAP_VERSION
from bunker.pixel.perspective import mayor_view, visible_to_mayor
from bunker.pixel.mail import compose
from bunker.pixel import choice as pixel_choice
from bunker.pixel.campaign import Campaign
from bunker.pixel.notebook import resident_notebook


class StaleWindow(ValueError):
    pass


class Residents:
    """Keep MLX loading and generation on a single worker thread."""
    def __init__(self, endpoint=None):
        from concurrent.futures import ThreadPoolExecutor
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.model = endpoint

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

    def menu_choice(self, messages, seed):
        def select():
            if self.model is None:
                self.model = load_responder()
            if not hasattr(self.model,'tokenizer'):
                return self.model.sample_action(messages,seed)
            return pixel_choice.choose(self.model,messages,seed)
        return self.worker.submit(select).result()

    def private_reply(self, name, letter, context):
        return compose(self, name, letter, context)


def write_checkpoint(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        try:
            out.write(json.dumps(data, ensure_ascii=False, separators=(',', ':')))
            out.flush()
            os.fsync(out.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


class Session:
    def __init__(self, path, offline=False, endpoint=None, *, campaign_entry=False):
        self.path = path
        self.crossroad = None
        self.mornings = []
        self.decisions = []
        self.live_model = not offline
        self.model = Residents(endpoint) if self.live_model else None
        self.model_label = "模型 API · " + endpoint.model if endpoint else "本机模型"
        self.world = (self.attach_residents(Campaign(18, opening='routine', map_version=MAP_VERSION))
                      if campaign_entry or not self.live_model else Shift(2010, self.model, map_version=MAP_VERSION))
        if isinstance(self.world, Campaign):
            self.remember_morning(self.world)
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

    def state(self, snapshot=None):
        if snapshot is None:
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
            records = facility_records(data)
            harvest = records['harvest']
            snapshot['environment'] = dict(water=data['water'], wilted=data['wilted'],
                                           harvestedLossToday=bool(data['wilted'] and harvest and harvest[-1]['day'] == self.world.day
                                                                   and harvest[-1].get('count') == data['wilted']),
                                           workPriority=pixel_jobs.priority(self.world), records=records,
                                           backlog=data['backlog'], board=board, lamps=deepcopy(data['workshop']))
            if 'repairQueue' in data:
                snapshot['environment']['repairQueue'] = deepcopy(data['repairQueue'])
        else:
            snapshot['environment'] = None
        if self.perspective == 'mayor':
            snapshot = mayor_view(snapshot)
        if self.live_model and snapshot['mode'] == 'shift' and self.model_label != "本机模型":
            snapshot['backend'] = self.model_label
        if not self.live_model and snapshot['mode'] == 'shift':
            snapshot.update(orders=[], backend='本机模型未启用')
        crossroad = None
        if self.crossroad and snapshot.get('outcome'):
            crossroad = {k:v for k,v in self.crossroad.items() if k != 'world'}
        days = [morning['day'] for morning in reversed(self.mornings)] if isinstance(self.world, Campaign) else []
        decisions = [{k:v for k,v in mark.items() if k != 'checkpoint'} for mark in reversed(self.decisions)]
        return dict(snapshot, sceneOpenings=['archive'], rewindDecisions=decisions, crossroad=crossroad, rewindDays=days, liveModel=self.live_model, resumed=self.resumed, perspective=self.perspective, revision=self.rev, canLoad=self.path.is_file())

    def secret_history(self, revision):
        if revision != self.rev:
            raise StaleWindow('现场已更新，请重新翻阅。')
        if not isinstance(self.world, Campaign):
            raise ValueError('请先开启市长任期。')
        rows = []
        for e in sorted(self.world.data['log'], key=lambda e: (e['day'], e['time'])):
            row = dict(id=e['id'], day=e['day'], time=e['time'], text=e['text'],
                       sender=e['from'], recipient=e['to'], kind=e['kind'], archiveAct=e.get('archiveAct'),
                       mayorSaw=visible_to_mayor(e))
            row.update({k:e[k] for k in ('place', 'because', 'replyTo') if e.get(k)})
            if e.get('archiveAct') == 'choice':
                row['decisionMail'] = deepcopy(e['inputs']['我收到的消息'])
                row['choiceRoute'] = e.get('choiceRoute', e.get('choiceMethod'))
                row['options'] = e['inputs']['可选行动']
                if 'modelAnswer' in e:
                    row['modelAnswer'] = e['modelAnswer']
            rows.append(row)
        return rows

    def notebook(self, name, revision):
        if self.perspective != 'observer':
            raise PermissionError('居民的随身簿仅在自由旁听时可以翻阅。')
        if revision != self.rev:
            raise StaleWindow('现场已更新，重新打开随身簿可查看最新记录。')
        if name not in ROSTER:
            raise ValueError('没有这位居民。')
        return resident_notebook(self.world, name)

    def restore(self, data):
        if data['mode']=='shift':
            world = Shift(data['world']['game']['decision_seed'],self.model,data['world'])
            mornings = []
        else:
            world = self.attach_residents(Campaign.restore(data['world']))
            mornings = data.get('mornings', [])
        self.decisions = data.get("decisions", [])
        self.mornings = mornings
        self.crossroad = data.get('crossroad')
        return world

    def attach_residents(self, world):
        world.responder = self.model.private_reply if self.live_model and world.starting_opening != "tutorial" else None
        selector = 'menu_choice' if world.data['mapVersion'] >= 3 else 'delegation_choice'
        world.decider = None if world.starting_opening == "tutorial" else getattr(self.model, selector, None)
        world.model_label = self.model_label
        world.on_civic_meeting = self.remember_meeting
        world.on_morning = self.remember_morning
        return world

    def remember_morning(self, world):
        self.decisions = [m for m in self.decisions if m["day"] >= world.day - 1]
        yesterday = [morning for morning in self.mornings if morning['day'] == world.day - 1]
        self.mornings = yesterday + [world.dump()]

    def remember_meeting(self, world):
        resolution = world.data['resolution']
        petition = world.data['petition']
        if resolution and resolution['day'] == world.day:
            kind, reason = 'resolution', '两把钥匙交接前'
        elif petition and petition['day'] == world.day:
            kind, reason = 'petition', '收到跨层联名时'
        else:
            return
        self.crossroad = dict(kind=kind, label=reason, day=world.day, hour=world.hour, world=world.dump())

    def dump(self):
        return dict(mode='shift' if isinstance(self.world, Shift) else 'campaign',world=self.world.dump(), perspective=self.perspective,
                    crossroad=self.crossroad, mornings=self.mornings, decisions=self.decisions)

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
        if kind=='advance' and cmd.get('target') not in ('shift','day','step','incident','quarter'):
            raise ValueError('请选择推进目标。')
        before = self.dump()
        if isinstance(self.world,Shift):
            before['world'] = deepcopy(before['world'])
        old_perspective = self.perspective
        snapshot = None
        if kind == 'perspective':
            value = cmd.get('value')
            if value not in ('observer', 'mayor'):
                raise ValueError('请选择旁听或市长视角。')
            self.perspective = value
        elif kind == 'revisit':
            if not isinstance(self.world,Campaign) or not self.world.data['outcome'] or not self.crossroad:
                raise ValueError('结束的任期才可回到记录中的交班现场。')
            self.decisions = [m for m in self.decisions if m['day'] < self.crossroad['day']]
            self.world = self.attach_residents(Campaign.restore(self.crossroad['world']))
            self.mornings = [m for m in self.mornings if m['day'] <= self.world.day]
        elif kind == 'rewind' and 'decision' in cmd:
            mark = next((m for m in self.decisions if m['id'] == cmd['decision']), None)
            if not mark or not isinstance(self.world, Campaign):
                raise ValueError('这条决定已不在当前时间线。')
            saved = json.loads(zlib.decompress(base64.b64decode(mark['checkpoint'])))
            if 'world' in saved:
                self.crossroad = saved['crossroad']
                saved = saved['world']
            elif self.crossroad and len(self.crossroad['world']['log']) > len(saved['log']):
                self.crossroad = None
            self.world = self.attach_residents(Campaign.restore(saved))
            self.decisions = self.decisions[:self.decisions.index(mark)]
            self.mornings = [m for m in self.mornings if m['day'] <= self.world.day]
        elif kind == 'rewind':
            day = cmd.get('day')
            morning = next((m for m in self.mornings if type(day) is int and m['day'] == day), None)
            if not isinstance(self.world, Campaign) or morning is None:
                raise ValueError('这一天没有可回溯的晨间记录。')
            self.world = self.attach_residents(Campaign.restore(morning))
            self.mornings = [m for m in self.mornings if m['day'] <= day]
            self.decisions = [m for m in self.decisions if m['day'] < day]
            if self.crossroad and self.crossroad['day'] >= day:
                self.crossroad = None
        elif kind == 'retry' and isinstance(self.world, Campaign):
            self.crossroad = None
            self.decisions = []
            self.mornings = []
            last = self.world.data
            opening = self.world.starting_opening
            self.world = self.attach_residents(Campaign(last['seed'], opening=opening, map_version=last['mapVersion'], profiles=last.get('profiles', 'classic')))
            self.remember_morning(self.world)
        elif kind=='new':
            seed=cmd.get('seed')
            if seed is None or seed=='':
                seed=secrets.randbits(31)
            if type(seed)!=int or not 0<=seed<2**32:
                raise ValueError('种子须为 0 至 4294967295 的整数。')
            if cmd.get('mode')=='campaign':
                self.world = self.attach_residents(Campaign(seed, opening=cmd.get('opening'), map_version=MAP_VERSION, profiles=cmd.get('profiles', 'classic')))
                if cmd.get('opening') in ('photo','archive') or cmd.get('profiles') == 'varied':
                    self.perspective = 'mayor'
            elif cmd.get('mode')=='shift':
                if not self.live_model:
                    raise ValueError('首班排班需要本机模型。十天任期可以直接游玩。')
                self.world=Shift(seed,self.model,map_version=MAP_VERSION)
            else:
                raise ValueError('未知开局。')
            self.crossroad = None
            self.decisions = []
            self.mornings = []
            if isinstance(self.world, Campaign):
                self.remember_morning(self.world)
        elif kind=='save':
            write_checkpoint(self.path, self.dump())
        elif kind=='load':
            if not self.path.is_file():
                raise ValueError('还没有存档。')
            archive = json.loads(self.path.read_text(encoding='utf-8'))
            self.world = self.restore(archive)
            seat = archive.get('perspective')
            if seat in ('observer','mayor'):
                self.perspective = seat
        elif kind in ('order','advance','letter','notice','prioritize'):
            if not self.live_model and isinstance(self.world, Shift):
                raise ValueError('这份首班存档使用本机模型。可查阅原记录，或新开十天任期。')
            try:
                if isinstance(self.world, Campaign):
                    if kind != 'advance':
                        label = cmd.get('text', '')
                        if kind == 'order':
                            label = next((o['label'] for o in self.world._orders() if o['id'] == cmd.get('id')), '')
                        elif kind == 'prioritize':
                            label = '调整检修排班'
                        prefix = '写给' + cmd['to'] + '：' if kind == 'letter' else '发布通告：' if kind == 'notice' else ''
                        history = {'world':before['world'], 'crossroad':before['crossroad']}
                        packed = zlib.compress(json.dumps(history, ensure_ascii=False).encode(), 1)
                        last_mark = int(self.decisions[-1]['id']) if self.decisions else 0
                        mark = dict(id=str(max(self.rev, last_mark) + 1),
                                    day=self.world.day, time=self.world.time, label=prefix + label[:100],
                                    checkpoint=base64.b64encode(packed).decode())
                        self.decisions = self.decisions + [mark]
                    snapshot = self.world.act(cmd, perspective=self.perspective)
                else:
                    snapshot = self.world.act(cmd)
                if isinstance(self.world,Campaign) and kind in ('order','prioritize') and (
                        not self.crossroad or self.crossroad['kind'] == 'order'):
                    prev = before['world']
                    self.crossroad = dict(kind='order', label='上一张调度单签发前',
                                          day=prev['day'], hour=prev['hour'], world=prev)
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
        return self.state(snapshot)


def serve(port, path, launch, offline=False, endpoint=None):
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
        _serve(port, path, launch, lease, preferred, offline, endpoint)


def _serve(port, path, launch, lease, preferred, offline, endpoint):
    session=Session(path, offline=offline or (endpoint is None and find_spec('mlx_lm') is None), endpoint=endpoint, campaign_entry=True)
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
            url = urlsplit(self.path)
            if url.path == '/api/secrets':
                try:
                    with session.lock:
                        events = session.secret_history(int(parse_qs(url.query)['revision'][0]))
                    return self.reply(200, events)
                except StaleWindow as error:
                    return self.reply(409, {'error':str(error)})
                except (KeyError, ValueError) as error:
                    return self.reply(400, {'error':str(error)})
            if url.path == '/api/notebook':
                params = parse_qs(url.query)
                try:
                    with session.lock:
                        data = session.notebook(params['name'][0], int(params['revision'][0]))
                    return self.reply(200, data)
                except PermissionError as error:
                    return self.reply(403, {'error':str(error)})
                except StaleWindow as error:
                    return self.reply(409, {'error':str(error)})
                except (KeyError, ValueError) as error:
                    return self.reply(400, {'error':str(error)})
            if url.path=='/api/state':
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


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=0)
    parser.add_argument('--open',action='store_true')
    parser.add_argument('--offline', action='store_true', help='使用居民规则运行十天任期，无需模型依赖')
    parser.add_argument('--save',type=Path,default=ROOT/'runs/pixel-game/save.json')
    parser.add_argument('--api-base', help='聊天模型服务基址，例如 http://127.0.0.1:8080/v1')
    parser.add_argument('--api-model', help='模型服务端公布的名称；密钥可写入 SILO_API_KEY')
    args=parser.parse_args()
    if bool(args.api_base) != bool(args.api_model) or (args.api_base and args.offline):
        parser.error('模型服务需同时指定 --api-base 和 --api-model，并关闭 --offline。')
    try:
        endpoint = ChatEndpoint(args.api_base, args.api_model, os.getenv('SILO_API_KEY')) if args.api_base else None
    except ValueError as error:
        parser.error(str(error))
    serve(args.port,args.save,args.open,args.offline,endpoint)


if __name__ == "__main__":
    main()
