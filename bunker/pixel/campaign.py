"""十天任期。只有推进操作走钟；一切能改变岗位归属的动作均由本地规则结算。"""
from copy import deepcopy
from hashlib import blake2b
import re

from bunker.pixel.bulletin import bulletin_answer
from bunker.pixel import delegation as pixel_delegation
from bunker.pixel.desk import morning_lead
from bunker.pixel import correspondence as pixel_correspondence
from bunker.pixel import appointments as pixel_appointments
from bunker.pixel import gathering as pixel_gathering
from bunker.pixel import training as pixel_training
from bunker.pixel import relief_mail as pixel_relief_mail
from bunker.pixel import jobs as pixel_jobs
from bunker.pixel import oldworks as pixel_oldworks
from bunker.pixel import work_advice as pixel_work_advice
from bunker.pixel import outside as pixel_outside
from bunker.pixel import testimony as pixel_testimony
from bunker.pixel import dissent as pixel_dissent
from bunker.pixel.promises import commitments
from bunker.pixel.mail import physical_request
from bunker.pixel.equipment import inspect_with_lamp
from bunker.pixel import waterwork as pixel_waterwork
from bunker.pixel import walk as pixel_walk
from bunker.pixel.perspective import visible_to_mayor
from bunker.pixel import archive_loan, break_walk, keepsake_consent, keepsakes
from bunker.pixel import photo as pixel_photo
from bunker.pixel import checkin as pixel_checkin
from bunker.pixel import whereabouts as pixel_whereabouts
from bunker.pixel import rest as pixel_rest
from bunker.pixel import pursuits as pixel_pursuits
from bunker.pixel.filter import request_filter_shift, start_filter_shift, finish_filter_shift, shift_hours
from bunker.pixel.space import ALIASES, CONTROL_MAP_VERSION, arrive, layout, route, encounters
from bunker.pixel.society import (
    ON_DUTY,
    DIARY_TAGS,
    personal_answer,
    annotate_memory, witnessed_answer,
    initialize, vary_starting_residents,
    remember_feeling,
    departure_views,
    speak_on_walk,
    keep_evening_plans,
    pass_relief_letters,
    settle_relief,
    first_dinner, revisit_dinner,
    suggest_release, proposal_rows, decide_proposal,
    water_receipt,
    post_water_receipt,
)
from bunker.agents.memory import recall, shorten
from bunker.simulation.term import names
from bunker.simulation.world import DEFAULT_PROFILES, ROSTER, load_people


HOURS = (8, 9, 12, 14, 16, 18, 20)
MAYOR = '市长'
DEPTS = ('机械部', '农场', 'IT部')
FLOORS = dict(zip(DEPTS, (1, 2, 3)))
BOARDS = dict(zip(DEPTS, ('下层换班板', '中层换班板', '上层换班板')))
PUMP, CANAL = '下层泵房', '中层水渠'
STATIONS = {PUMP: ('陈冬', '季师傅', '阿岚'), CANAL: ('林禾', '唐梅', '许澄')}
LOAN = tuple(n for n, r in ROSTER.items() if r['联班轮值'] and '代表' not in r['岗位'])
ORDERS = {
    'one': '按约借一班，晚班归建',
    'extend': '续借三班，推迟轮休',
    'rest': '派替班员兑现补休',
    'water': '派支援班清理水渠',
    'teach': '留出师徒实习班',
}
# 工单、验收人、当日新来的检修件、晚间灌溉所需格数。
DAYS = (
    ('进水口漏油的垫圈', '陈冬', 2, 1),
    ('苗床分水阀', '林禾', 1, 2),
    ('泵房压力表', '卢青', 2, 1),
    ('夜间照明线', '秦雨', 2, 1),
    ('第二畦的旧滤网', '唐梅', 1, 2),
    ('备用机的传动带', '季师傅', 2, 1),
    ('仓房回流管', '江柏', 1, 1),
    ('新苗的滴灌头', '周梨', 2, 2),
    ('下层应急灯', '林澈', 2, 1),
    ('交接用的末端水表', '顾言', 1, 2),
)
# 自己约的饭伴和要交换的东西；当天能否碰上取决于两人的工作和精力。
SUPPERS = (
    ('周梨', '阿岚', '一把留种的豆荚'),
    ('吴禾', '孟兰', '一份手抄工单纸'),
    ('江柏', '柏宁', '一盏修好的手灯'),
    ('罗川', '童宁', '一册老种名'),
    ('秦雨', '沈安', '两段备用灯线'),
    ('卢青', '苏牧', '一把校准扳手'),
    ('何晓', '唐梅', '一碗新豆汤'),
    ('许澄', '周梨', '一小包干种子'),
    ('林澈', '江柏', '一块旧灯罩'),
)
COUNCIL = '中层换班板'


def floor_at(name, place):
    for level, prefix in enumerate(('下层', '中层', '上层'), 1):
        if place.startswith(prefix):
            return level
    return FLOORS[ROSTER[name]['部门']]


class Campaign:
    """responder(name, inbound_text, context: list[str]) 可选，只生成私信答复的措辞。"""

    def __init__(self, seed=18, responder=None, *, opening=None, decider=None, map_version=CONTROL_MAP_VERSION,
                 resident_tables=True, negotiated_relief=True, everyday_walks=None, profiles="classic"):
        if opening is None:
            opening = 'rupture' if seed % 8 == 7 else 'routine'
        if opening not in ('formal', 'tutorial', 'archive', 'seed', 'routine', 'rupture', 'oldworks', 'photo') or (opening == 'oldworks' and map_version < 3):
            raise ValueError('请选择上任时的地堡状况。')
        if profiles not in ("classic", "varied"):
            raise ValueError("无法识别居民属性配置。")
        roster = load_people(DEFAULT_PROFILES)
        self.responder = responder
        self.decider = decider
        self.model_label = "本机模型"
        self.data = {
            'version': 2,
            'mapVersion': map_version,
            'seed': seed,
            'startingOpening': opening,
            'profiles': profiles,
            'day': 1,
            'hour': 8,
            'people': {},
            'log': [],
            'water': 4,
            'damage': None,
            'custody': None,
            'dinner':None,
            'backlog': 0,
            'spares': 0,
            'workshop': [],
            'wilted': 0,
            'reply_backend': '',
            'training': 0,
            'loan_end': 0,
            'loan_mode': '',
            'support': '',
            'support_used': False,
            'today_order': '',
            'site_crew': [],
            'rested': [],
            'pledges': [],
            'pending': [],
            'delegations': [],
            'tables': [],
            'residentTables': resident_tables,
            'negotiatedRelief': negotiated_relief,
            'peerRelief': map_version >= 3 and negotiated_relief,
            'everydayWalks': map_version >= 3 if everyday_walks is None else everyday_walks,
            'relief': [],
            'notices': [],
            'petition': None,
            'resolution': None,
            'handovers': [],
            'outcome': None,
        }
        for n, p in roster.items():
            self.people[n] = {
                'place': p.location,
                'activity': '开工前清点工具',
                'energy': p.energy,
                'concern': p.concern,
                'trust': p.trust,
                'priority': p.priority,
                'debt': 0,
                'memory': [],
                'observed_loan': None,
                'assignment': '',
                'shift': '',
                'heard': [],
            }
        if opening in ("formal", "tutorial", "archive"):
            self.data.update(workIntake=[], termDays=2 if opening == "archive" else 12,
                             quietDays=2 if opening == "tutorial" else 1, water=6)
        if opening == "seed":
            self.data["workIntake"] = []
            condition = self._roll("地堡", "上一班交接", hour=8)
            if condition < 25:
                opening = "rupture"
            elif condition < 62 and map_version >= 3:
                opening = "oldworks"
            else:
                opening = "routine"
        self._initialize_residents()
        if profiles == "varied":
            vary_starting_residents(self)
        if map_version >= 3 and opening != 'photo':
            keepsakes.inherit(self)
        if opening == 'rupture':
            self._open_damaged_shift()
        pixel_jobs.initialize(self.data)
        if opening == 'oldworks':
            pixel_oldworks.inherit(self)
        if opening == "photo":
            pixel_photo.open_case(self)
        else:
            self._morning()
        if opening == "archive":
            archive_loan.open_case(self)
        pixel_whereabouts.stamp(self)

    @property
    def people(self):
        return self.data['people']

    def _open_damaged_shift(self):
        d = self.data
        d.update(water=1, backlog=d['backlog'] + 4, damage={'active': True})
        overnight = sorted(LOAN, key=lambda n: self._roll(n, '昨夜抢修'))[:3]
        damage_text = f'昨夜爆管，蓄水只剩1/6格，现有{d["backlog"]}件旧工单未修。{names(overnight)}各新增一班欠休。14时巡水，16时议班。'
        report = self._post('夜班交接台', damage_text, 'damage')
        pixel_jobs.received(self, '爆管抢修件', 4, report)
        self._letter('陈冬', MAYOR, damage_text + '若水渠连续见底，两层工人可能要求自行调泵。可先派替班员清渠。')
        for n in overnight:
            p = self.people[n]
            p['debt'] += 1
            p['energy'] -= 12
            e = self._letter('夜班交接台', n, '昨夜爆管你多留了一班。你的欠休簿已签一班，待实际替岗后销账。', 'damage')
            self._remember(n, 'overtime', '我昨夜抢修爆管，欠休一班。', e['id'])

    def _initialize_residents(self):
        occupied = []
        for n, p in self.people.items():
            initialize(n, p)
            if 'activityNode' not in p:
                p['activityNode'] = [self.day, self.hour]
                if self.hour > 12 and ('午饭' in p['activity'] or '吃自带的饭' in p['activity']):
                    p['activity'] = self._idle_activity(n)
            if not p.get('route'):
                p['route'] = [arrive(n, p['place'], occupied, self.data['mapVersion'])]
            occupied.append(p['route'][-1])

    @property
    def opening(self):
        d = self.data
        if "photo" in d:
            return "photo"
        if "machineWear" in d:
            return "oldworks"
        return "rupture" if d["damage"] is not None else "routine"

    @property
    def starting_opening(self):
        return self.data.get("startingOpening", "seed" if "workIntake" in self.data else self.opening)

    @property
    def day(self):
        return self.data['day']

    @property
    def hour(self):
        return self.data['hour']

    @property
    def minute(self):
        return self.hour * 60 + self.data.get('photo', self.data).get('minuteOfHour', 0)

    @property
    def time(self):
        return f'{self.hour:02d}:{self.minute % 60:02d}'

    def _roll(self, name, purpose, *, hour=None):
        bits = f"{self.data['seed']}/{self.day}/{self.hour if hour is None else hour}/{name}/{purpose}".encode()
        return int.from_bytes(blake2b(bits, digest_size=4).digest(), 'big') % 100

    def _event(self, kind, sender, target, text, **extra):
        log = self.data['log']
        e = {
            'id': f'c{len(log) + 1}',
            'day': self.day,
            'time': self.time,
            'kind': kind,
            'from': sender,
            'to': target,
            'text': text,
            **extra,
        }
        log.append(e)
        return e

    def _remember(self, name, tag, text, source, *, observed_at=None):
        remember_feeling(self.people[name], tag)
        event = self.data['log'][int(source[1:])-1]
        day, time = observed_at or (event['day'], event['time'])
        note = {'day': day, 'time': time, 'tag': tag, 'text': text, 'source': source}
        annotate_memory(note, event, name)
        p = self.people[name]
        p['memory'].append(note)
        if tag in DIARY_TAGS:
            p['diary'].append(note.copy())
            del p['diary'][:-50]

    def _letter(self, sender, target, text, tag='letter', **extra):
        e = self._event('letter', sender, target, text, **extra)
        if sender in self.people:
            self._remember(sender, f'sent:{tag}', f'我写给{target}：{text}', e['id'])
        if target in self.people:
            self._remember(target, tag, f'{sender}写来：{text}', e['id'])
        return e

    def _post(self, sender, text, tag='board'):
        e = self._event('notice', sender, '三层换班板', text)
        self.data['notices'].append(e['id'])
        e['tag'] = tag
        return e

    def _talk(self, sender, target, text, tag='talk'):
        place = self.people[sender]['place']
        if place != self.people[target]['place']:
            raise RuntimeError('当面交流需要两人同时在场')
        e = self._event('talk', sender, target, text, place=place)
        for n in (sender, target):
            self._remember(n, tag, f'{place}，{sender}对{target}说：{text}', e['id'])
        return e

    def _move(self, name, place, activity):
        p = self.people[name]
        if p.get('breakTrip', {}).get('archiveSource'):
            # A scheduled job can interrupt an errand. The resident must route again from here.
            del p['breakTrip']
        if p['place'] != place:
            occupied = [other['route'][-1] for n, other in self.people.items() if n != name]
            destination = arrive(name, place, occupied, self.data['mapVersion'])
            p['route'].extend(route(p['route'][-1], destination, self.data['mapVersion'])[1:])
        p.update(place=place, activity=activity, activityNode=[self.day, self.hour])

    def _idle_activity(self, name):
        p = self.people[name]
        if p['shift'] == '补休':
            return '本班已有人接替，正在补休'
        if p['shift'] in ON_DUTY:
            return f"继续值守{p['place']}"
        if p['place'] == ROSTER[name]['地点']:
            return f"照看{ROSTER[name]['岗位']}的本岗"
        if p['place'] in BOARDS.values():
            return '在换班板旁歇脚'
        if p['place'] == '下层检修台':
            return '留在检修台照看拆下的零件'
        return f"在{p['place']}歇一会儿"

    def _action(self, name, text, tag=None):
        p = self.people[name]
        e = self._event('action', name, '', text, place=p['place'])
        if tag:
            self._remember(name, tag, text, e['id'])
        return e

    def _recent(self, name, tag, days=2):
        return [m for m in self.people[name]['memory'] if m['tag'] == tag and self.day - m['day'] < days]

    def _read_board(self, name):
        p = self.people[name]
        if p['place'] not in BOARDS.values():
            return
        for key in self.data['notices']:
            if key in p['heard']:
                continue
            e = self.data['log'][int(key[1:]) - 1]
            if e.get('postedAt') and e['postedAt'] != p['place']:
                continue
            if self.day - e['day'] > 1:
                continue
            p['heard'].append(key)
            if 'loanEnd' in e:
                p['observed_loan'] = {'mode': e['loanMode'], 'end': e['loanEnd']}
            self._remember(name, e['tag'], f"在{p['place']}读到{e['from']}的原文：{e['text']}", key,
                           observed_at=(self.day, self.time))
            if e.get('photo') == 'published':
                read = self._action(name,'在'+p['place']+'读到回执：'+e['text'], 'receipt_read')
                read.update(photo='receipt_read', because=key, account=e['text'], signers=e.get('signers', []))
            elif e.get('keepsakeAction') == 'post':
                keepsakes.read(self, name, e)
            elif e['tag'] in ('notice','table_poster'):
                archive_read = e['from'] == MAYOR and archive_loan.read_notice(self, name, e)
                if not archive_read:
                    self._action(name, f"读到{e['from']}署名的通告：“{shorten(e['text'], 80)}”")
                pixel_gathering.read_and_relay(self, name, e)
                if e['tag'] == 'notice' and not e.get('keepsakeAction'):
                    keepsake_consent.after_read(self, name, e)

    @property
    def term_days(self):
        return self.data.get('termDays', 10)

    def today_work(self):
        scheduled = DAYS[min(self.day, len(DAYS)) - 1]
        if "workIntake" not in self.data:
            return scheduled
        job = self.data["workIntake"][-1]["job"]
        title, inspector, quantity, _ = next(row for row in DAYS if row[0] == job)
        return title, inspector, quantity, scheduled[3]

    def _select_work(self):
        intake = self.data["workIntake"]
        # Preserve the first pump inspection and the last formal handover.
        if self.day in (1, self.term_days):
            intake.append(dict(job=DAYS[0 if self.day == 1 else -1][0]))
            return
        seen = {batch["job"] for batch in intake}
        options = [row for row in DAYS[1:-1] if row[0] not in seen]
        if not options:
            options = list(DAYS[1:-1])
        reason = ""
        basis = None
        reading = next((e for e in reversed(self.data["log"])
                        if e["day"] == self.day - 1 and "meter" in e and e["to"] == MAYOR), None)
        water_jobs = [row for row in options if any(w in row[0] for w in ("水阀", "水泵", "泵房", "滤网", "滴灌"))]
        if reading and reading["meter"] <= 2 and water_jobs:
            options = water_jobs
            basis = reading["id"]
            reason = f"昨天巡水只读到{reading['meter']}格，今天先查供水件。"
        elif self.data["backlog"] >= 3:
            smallest = min(row[2] for row in options)
            options = [row for row in options if row[2] == smallest]
            slip = self._event("report", "检修台", "值班登记台",
                               f"晨间清点，架上留着{self.data['backlog']}件未验。", public=True)
            basis = slip["id"]
            reason = f"台上还压着{self.data['backlog']}件，今天先接小批。"
        job = max(options, key=lambda row: (self._roll(row[0], "本班待验"), row[0]))[0]
        intake.append(dict(job=job, reason=reason, basis=basis))

    def _morning(self):
        d = self.data
        if 1 < self.day <= d.get('quietDays', 0):
            d['water'] = 6
            self._letter('水渠巡检台', MAYOR, '夜班已补满蓄水，今天可以跟班熟悉巡水流程。')
        if "workIntake" in d:
            self._select_work()
        job, inspector, added, demand = self.today_work()
        used = min(added, d['spares'])
        d['spares'] -= used
        pixel_jobs.start_shift(self)
        d.update(
            support='',
            support_used=False,
            today_order='',
            site_crew=[],
            rested=[],
            backlog=d['backlog'] + added - used,
        )
        if used:
            self._event('report', '检修台', MAYOR, f'昨晚备好的{used}件替换件装上了，今日工单免拆这一批。')
        for n, p in self.people.items():
            p['assignment'] = p['shift'] = ''
            self._move(n, ROSTER[n]['地点'], f"在岗，清点{ROSTER[n]['岗位']}的交班记录")
            if self.day > 1:
                p['energy'] = min(94, p['energy'] + (8 if p['debt'] else 15))
                pixel_pursuits.before_work(self, n)
        opening = f"今天要验收{job}。连同旧件共{d['backlog']}件"
        if used == added:
            opening = f"{job}已装上预备件。" + (f"架上还留旧件{d['backlog']}件" if d['backlog'] else "当前无件待修")
        evidence = {}
        if "workIntake" in d:
            batch = d["workIntake"][-1]
            if batch.get("basis"):
                forwarded = self._letter("值班登记台", inspector, batch["reason"] + f"请接{job}这批。",
                                         "intake_slip", because=batch["basis"])
                evidence = {"because": batch["basis"], "intakeSlip": forwarded["id"]}
            opening = batch.get("reason", "") + opening
        receipt = self._letter(inspector, MAYOR, opening + f"，晚间苗床要用{demand}格水。",
                     facilityRecord=dict(kind='opening', count=d['backlog']), **evidence)
        pixel_jobs.received(self, job, added - used, receipt)
        if self.day == 1:
            self._post('三部门代表', '三层约定：检修可以借调一班，晚班归原岗。续借要记轮休；泵房和水渠各留一把市政钥匙。', 'agreement')
            self._letter('林禾', MAYOR, '我白天在中层水渠。借我去修泵的话，烦请给水渠留人。晚上点名时我想回原岗。')
        if d['loan_mode'] == 'extend' and d['loan_end'] >= self.day:
            self._assign_loan()
        if self.day == 1:
            first_dinner(self, SUPPERS)

    def _assign_loan(self):
        end = self.data['loan_end']
        for n in LOAN:
            self.people[n]['assignment'] = self.data['loan_mode']
            if self.hour < 9:
                text = f'本次借至第{end}日晚。白班请到下层检修台；到点办理归建。'
            else:
                text = f'白班点名已结束，原有签到照录。晚班期限改为第{end}日晚，今晚' + (
                    '归还原岗。' if self.data['loan_mode'] == 'one' else '继续留台。'
                )
            self._letter('市政排班室', n, text, 'order')

    def _orders(self):
        if "photo" in self.data:
            return pixel_photo.orders(self)
        if self.data['outcome'] or self.hour >= 18:
            return []
        used = (self.data['today_order'], self.data['support'])
        available = [k for k in ORDERS if k not in used]
        if self.data['support_used']:
            available = [k for k in available if k in ('one', 'extend')]
        elif self.hour >= 12 and 'teach' in available:
            available.remove('teach')
        labels = ORDERS.copy()
        if self.data['mapVersion'] >= 3 and self.hour < 9 and any(self.people[n]['assignment'] for n in LOAN):
            available.insert(0, 'cancel_loan')
            labels['cancel_loan'] = '撤回借班，今早各留原岗'
            if self.data['loan_mode'] == 'extend':
                labels['one'] = '缩至一班，今晚归建'
                end = min(self.term_days, self.day + 2)
                labels['extend'] = ('重申借班至' if end == self.data['loan_end'] else '续借至') + f'第{end}日晚班'
        if 'rest' in available:
            labels['rest'] = pixel_rest.label(self)
        if 'water' in available:
            labels['water'] = pixel_waterwork.order_label(self)
        if 'teach' in available:
            labels['teach'] = pixel_training.order_label(self)
        if self.hour >= 9:
            # 今天的点名不可补签；只有已经下发的本班才有晚班期限可以改。
            current = next((self.people[n]['assignment'] for n in LOAN if self.people[n]['assignment']), '')
            available = [k for k in available if k not in ('one', 'extend') or (current and k != current)]
            labels.update(one='撤回续借，今晚归还借班人员', extend='延长已点名借班，晚班继续留台')
        archive_options = archive_loan.choices(self)
        if self.starting_opening == 'archive':
            return archive_options
        options = [{'id': k, 'label': labels[k]} for k in available]
        return archive_options + options + [choice for row in proposal_rows(self) for choice in row['choices']] + keepsakes.orders(self)

    def _order(self, key):
        if "photo" in self.data:
            return pixel_photo.order(self, key)
        offered = {o['id']: o['label'] for o in self._orders()}
        if key not in offered:
            raise ValueError('这张调度单当前不能签发。')
        d = self.data
        if key.startswith('archive/'):
            archive_loan.instruction(self, key.split('/')[1])
            return
        if key.startswith('keepsake/'):
            _, item, action = key.split('/')
            keepsakes.file_entry(self, item, action, BOARDS)
            return
        if key.startswith('proposal/'):
            decide_proposal(self,key)
            return
        if key == 'cancel_loan':
            d.update(today_order=key, loan_mode='', loan_end=0)
            notice = self._post(MAYOR, '点名前撤回借班。今早各留原岗，在原处登记。', 'order')
            notice.update(loanMode='cancelled', loanEnd=self.day)
            for n in LOAN:
                if self.people[n]['assignment']:
                    self.people[n]['assignment'] = ''
                    self._letter('市政排班室', n, notice['text'], 'recall', because=notice['id'])
            return
        if key in ('one', 'extend'):
            d.update(today_order=key, loan_mode=key, loan_end=min(self.term_days, self.day + (2 if key == 'extend' else 0)))
            self._assign_loan()
            if d['resolution']:
                for n in d['resolution']['roster'].values():
                    msg = '三班调度已撤回，今晚按约归建。' if key == 'one' else '市政决定继续续借三班。'
                    self._letter('市政排班室', n, msg, 'recall' if key == 'one' else 'renew')
            term = f"借至第{d['loan_end']}日晚班"
            e = self._post(MAYOR, f'{offered[key]}。{term}；泵房与水渠晚班仍由市政安排。', 'order')
            e.update(loanMode=key, loanEnd=d['loan_end'])
        else:
            d['support'] = key
            for n in ('苏牧', '许澄'):
                self._letter('市政排班室', n, f'新的支援单：{offered[key]}。请在本次交班前接岗。', 'support')
            self._post(MAYOR, f'今日两名替班员的支援单已改为“{offered[key]}”。', 'order')['supportOrder'] = key

    def _promise(self, text, source, private=None):
        for name, due, kind in commitments(text, self.day, self.people, private, self.term_days):
            self.data['pledges'].append(dict(to=name, source=source, due=due, text=text, kind=kind))

    def _reply(self):
        # Replies are delivered at the next clock node. They consume only the recipient's perspective.
        messages, self.data['pending'] = self.data['pending'], []
        now = pixel_delegation.when(self.day, self.minute)
        for msg in messages:
            if msg.get("replyAt", 0) > now:
                self.data["pending"].append(msg)
                continue
            n, text = msg['to'], msg['text']
            request = msg.get('delegation')
            if 'delegation' not in msg and msg.get('source'):
                source = self.data['log'][int(msg['source'][1:])-1]
                request = pixel_delegation.parse_request(text, n, source['day'])
            if request is not None:
                pixel_delegation.accept_request(self, msg, request)
                continue
            original_text = text
            paper = self.data['log'][int(msg['source'][1:])-1] if msg.get('source') else None
            if paper:
                text = pixel_correspondence.anchor_dates(text, paper['day'], self.day)
            p = self.people[n]
            context = [
                f"我是{ROSTER[n]['部门']}的{ROSTER[n]['岗位']}。{p['priority']}",
                f"第{self.day}天 {self.time}，我在{p['place']}，{p['activity']}。",
                f"欠我{p['debt']}班轮休，精力{p['energy']}。",
                *recall([f"〔{m['basis']}〕{m['text']}" for m in p['memory'] if m['basis'] not in ('市长来信','本人去信')], text),
            ]
            if paper and paper['day'] != self.day:
                context.append(f"这封信写于第{paper['day']}天{paper['time']}。信里的相对日期以写信日为准。")
            chain = []
            if msg.get('replyTo'):
                parent = pixel_correspondence.addressed_letter(self, n, msg['replyTo'])
                chain = pixel_correspondence.history(self, n, parent)
                context.extend('这串来往信件：' + e['from'] + '写给' + e['to'] + '：“' + shorten(e['text'], 320) + '”'
                               for e in reversed(chain[:4]))
            personal_topic = None
            errand = physical_request(text, p['place'])
            grounded = pixel_photo.testimony(self, n, text, chain[0] if chain else None) if "photo" in self.data else None
            outlook = pixel_outside.opinion(self, n, text, chain, keepsakes.ITEMS) if "photo" not in self.data else None
            if grounded is None:
                grounded = archive_loan.reply(self, n, msg, chain)
                if grounded:
                    paper.setdefault('archiveAct', 'question')
            if outlook:
                grounded = outlook[:2]
            if grounded is None:
                grounded = keepsakes.answer(self, n, text, chain)
            if grounded is None:
                grounded = pixel_correspondence.request_receipt(self, msg, chain)
            if grounded is None:
                grounded = pixel_work_advice.personal_repairs(self, n, text, chain, paper['day'] if paper else self.day)
            if grounded is None:
                grounded = pixel_work_advice.intake_answer(self, n, text, chain)
            if grounded is None:
                grounded = pixel_whereabouts.answer(self, n, text, chain[0] if chain else None)
            if grounded is None:
                grounded = pixel_correspondence.answer(self, n, chain, text)
            if grounded is None and self.data['mapVersion'] >= 3:
                grounded = (pixel_work_advice.opinion(self, n, text) or pixel_work_advice.bench_total(self, n, text)
                            or pixel_work_advice.water_level(self, n, text))
            if grounded is None:
                grounded = pixel_walk.answer(self,n,text)
            if grounded is None:
                grounded = pixel_relief_mail.answer(self,n,msg,chain)
                if grounded and grounded[1] and pixel_relief_mail.source(self,grounded[1]).get('coverAction')=='agreed':
                    suggest_release(self)
            if grounded is None:
                grounded = pixel_gathering.query(self, p, text)
            if grounded is None:
                grounded = pixel_training.query(self, n, text)
            if grounded is None:
                grounded = pixel_delegation.query(self, n, text)
            if grounded is None:
                grounded = (errand, None) if errand else bulletin_answer(p, text, self.day)
            if grounded is None:
                grounded = pixel_appointments.answer(self, n, text)
            if grounded is None:
                grounded = pixel_dissent.query(self,n,text)
            if grounded is None:
                personal_topic = pixel_checkin.reply(self, n, text, chain)
                if personal_topic:
                    grounded = personal_topic[:2]
            if grounded is None:
                grounded = personal_answer(n, p, text, self.day, self.hour, msg.get('source'))
            if grounded is None:
                grounded = witnessed_answer(n,p,text,self.day)
            if grounded is None:
                grounded = pixel_delegation.unclear_contact(text)
            if self.data['mapVersion'] >= 3:
                if grounded is None:
                    grounded = pixel_testimony.reply(self,n,text)
                elif not grounded[1] and grounded[0].startswith('我没有亲历记录可以确认'):
                    better = pixel_testimony.reply(self,n,text)
                    if better and better[1]:
                        grounded = better
            if grounded is not None:
                answer = grounded[0]
            elif p['debt']:
                answer = f"我收到你的信了。账上还欠我{p['debt']}班轮休，能把替我的人写进班表吗？"
            elif p['assignment']:
                answer = '我读过给我的借调单了。交班时请看点名簿，我现在还在' + p['place'] + '。'
            elif re.search(r'水|泵|检修', text) and self._recent(n, 'dry'):
                answer = '我亲眼看见水位落到红线。请派人来清水渠的滤网。'
            else:
                answer = f"你写的“{shorten(original_text, 32)}”我收到了。我在{p['place']}，正{p['activity']}。"
            origin = '本人记录' if grounded is not None else '本地规则'
            if self.responder and grounded is None:
                try:
                    result = self.responder(n, original_text, context)
                except Exception:
                    # 模型是可选的措辞接口，故障时仍按收件人所知回信并继续走钟。
                    result = None
                if isinstance(result, str) and result.strip():
                    if pixel_delegation.unsupported_promise(result):
                        answer = '我还没有为这件事排上投信。请写明一位收件人，并把要我代寄的原话单独引出来。'
                        origin = '本人记录'
                    else:
                        answer, origin = result.strip()[:2000], self.model_label
            self.data['reply_backend'] = origin
            letter = self._letter(n, MAYOR, answer)
            if paper and paper.get('archiveAct'):
                letter['archiveAct'] = 'answer'
            letter['backend'] = origin
            if outlook:
                letter.update(outlook[2])
            if personal_topic:
                letter['topicSelection'] = personal_topic[2]
            if msg.get('source'):
                letter['replyTo'] = msg['source']
            if grounded and grounded[1]:
                letter['because'] = grounded[1]
                if letter.get('archiveAct') == 'answer':
                    basis = self.data['log'][int(grounded[1][1:])-1]
                    letter['mentionedResidents'] = [who for who in dict.fromkeys((basis['from'],basis['to']))
                                                    if who in self.people and who != n and who in answer]

    def _loan_attends(self, name):
        p = self.people[name]
        if not p['assignment']:
            return False
        if p['assignment'] == 'one' and p['debt'] < 2:
            return True
        # 同一张单可能有人签收后拒绝，再次开工取决于本人的负担和倾向。
        willingness = p['energy'] + p['trust'].get(MAYOR, 50) // 3 - p['debt'] * 15
        return willingness >= 24 + self._roll(name, '借调点名') // 4

    def _work(self):
        job, inspector, _, _ = self.today_work()
        lot = pixel_jobs.next_lot(self)
        batch = (lot['job'] or '未分项工件') if lot else job
        crew = []
        for n in LOAN:
            p = self.people[n]
            if self._loan_attends(n):
                crew.append(n)
                if self.data['backlog']:
                    self._move(n, '下层检修台', f'在台前拆检{batch}')
                    attendance = self._action(n, f'已到检修台，领了工具，准备检修{batch}。', 'worked')
                else:
                    self._move(n, '下层检修台', '按排班签到，工件架已空')
                    attendance = self._action(n, '借调点名到场，工件架空着，只签了到场簿。', 'bench_attendance')
                if lot and lot['source']:
                    attendance['because'] = lot['source']
            elif p['assignment']:
                self._action(n, f"在{p['place']}留下原岗签到，拒绝这一次借班。", 'refusal')
                self._letter(n, MAYOR, '这次检修我留在原岗。点名簿可以核对；再借请先给我排休。')
        self.data['site_crew'] = crew
        operator = pixel_oldworks.morning_operator(self, crew) if 'machineWear' in self.data else None
        repaired = min(self.data['backlog'], 1 + len(crew) // 2)
        records = []
        if 'repairQueue' in self.data:
            records, manual = pixel_oldworks.regular_shift(self, repaired)
            repaired = sum(row['count'] for row in records)
            lamp_job = pixel_jobs.matching(self, electric=True)
            if lamp_job and pixel_jobs.is_electric(job):
                extra = inspect_with_lamp(self, lamp_job['job'], inspector, lamp_job['count'])
                records.extend(pixel_jobs.settle(self, extra, source=lamp_job['source']))
                repaired += extra
        else:
            repaired += inspect_with_lamp(self, job, inspector, self.data['backlog'] - repaired)
            self.data['backlog'] -= repaired
        signed = None
        if operator and records:
            signed = self._action(operator, '按台上工签验收：' + '、'.join(
                f"{r['job'] or '未分项工件'}{r['count']}件" for r in records) + '。', 'bench_signature')
            signed['repairs'] = deepcopy(records)
            if operator not in crew:
                self.people[operator]['energy'] = max(0, self.people[operator]['energy'] - 4)
        actual_jobs = '、'.join(dict.fromkeys(r['job'] or '未分项工件' for r in records))
        heading = actual_jobs or (job if repaired else '空台')
        report = self._event(
            'report', '检修台', MAYOR, f"{heading}点名：借班到场{names(crew)}；含常班共验收{repaired}件，待修{self.data['backlog']}件。"
            + pixel_jobs.older_receipt(records, self.day)
            + ('进给丝杠仍卡住，余下工时无法开机。' if 'repairQueue' in self.data and manual else ''),
            facilityRecord=dict(kind='roll', count=self.data['backlog']),
        )
        if self.data['mapVersion'] >= 3:
            pixel_work_advice.remember_register(self, report)
        if records:
            report['repairs'] = records
            if self.data.get('workPriority'):
                report['priorityOrder'] = self.data['workPriority']['order']
            if operator:
                report.update(repairSigner=operator, because=signed['id'])
                work = sum(r['count'] for r in records if not r.get('machine'))
                pixel_oldworks.load(self, 'lathe', work, operator)
        for n in crew:
            self.people[n]['energy'] = max(0, self.people[n]['energy'] - 9)
        revisit_dinner(self)

    def _lunch(self):
        groups = {}
        mentor, pupil = pixel_training.MENTOR, pixel_training.PUPIL
        d = self.data
        funded = d['support'] == 'teach'
        plan = pixel_training.lunch_plan(self)
        teaching = plan['ordinary']
        for n, p in self.people.items():
            if n in (mentor, pupil) and teaching:
                self._move(n, '下层工具间', '一起校准备用压力表')
            elif funded and n in plan['staff']:
                self._move(n, pixel_training.BENCH, '到盲校台报到')
            elif n not in d['site_crew'] and self._roll(n, '午饭') < 66:
                room = BOARDS[ROSTER[n]['部门']]
                self._move(n, room, '吃午饭，翻看换班板')
                self._read_board(n)
                groups.setdefault(room, []).append(n)
            elif n not in d['site_crew']:
                self._move(n, ROSTER[n]['地点'], '留守岗位，吃自带的饭')
                pixel_pursuits.home_break(self, n)
        if teaching:
            pixel_training.teach(self)
        if funded:
            pixel_training.supported_lesson(self, plan)
        for group in groups.values():
            if len(group) < 2:
                continue
            group.sort(key=lambda n: self._roll(n, '饭友'))
            a, b = group[:2]
            known = [
                m
                for m in self.people[a]['memory']
                if self.day - m['day'] < 2
                and m['tag'] in ('notice', 'dry', 'worked')
                and (not d['everydayWalks'] or pixel_walk.shareable_topic(a,m['tag'],pixel_walk.original(self,m['source'])))
                and all(m['source'] != seen['source'] for seen in self.people[b]['memory'])
            ]
            if known and self._roll(a, '开口') < self.people[a]['trust'].get(b, 50) + 20:
                subject = known[-1]
                talk = self._talk(a, b, '我这边记着一件事：' + shorten(subject['text'], 96), 'hearsay')
                talk['because'] = subject['source']
                if subject['tag'] == 'notice':
                    self._remember(b, 'notice_relay', f"{a}在{self.people[a]['place']}对我说：" + shorten(subject['text'], 96), talk['id'])
            else:
                continue
            self.people[b]['trust'][a] = min(100, self.people[b]['trust'].get(a, 48) + 2)
        for group in groups.values():
            pixel_pursuits.share_at_board(self, group)

    def _water_round(self):
        d = self.data
        job, _, _, draw = self.today_work()
        borrowed = '林禾' in d['site_crew']
        if 'repairQueue' in d:
            batch = pixel_jobs.matching(self, electric=False)
            if batch and pixel_training.independent_check(self, batch['job']):
                receipt = d['log'][-1]
                receipt['repairs'] = pixel_jobs.settle(self, 1, source=batch['source'])
        else:
            d['backlog'] -= pixel_training.independent_check(self, job)
        supply = 0 if borrowed else 1
        if d['support'] == 'water':
            supply += pixel_waterwork.work(self)
        gate = pixel_oldworks.broken(self, 'gate')
        leak = int(bool(gate)) if 'machineWear' in d else int(d['backlog'] >= 4)
        d['water'] = max(0, min(6, d['water'] + supply - draw - leak))
        witnesses = ['唐梅', '晚班领班']
        if not borrowed:
            witnesses.append('林禾')
        for n in witnesses:
            self._move(n, CANAL, '核水表，逐畦查苗床')
        tag = 'dry' if d['water'] <= 2 else 'water'
        reading = f"水表还剩{d['water']}格。今天灌溉用了{draw}格，补进{supply}格" + ('，尾渠回位阀仍合不严，多漏掉一格。' if gate else '，积压未修的管线又漏掉一格。' if leak else '。')
        self._talk(witnesses[0], witnesses[1], reading, tag)
        for n in witnesses[2:]:
            self._action(n, reading, tag)
        self._letter('唐梅', MAYOR, reading + ('苗床到红线，请派支援班清滤网。' if tag == 'dry' else '苗床已浇。'), tag)['meter'] = d['water']
        self._letter('晚班领班', '陈冬', reading, tag)
        if tag == 'dry' and '林禾' not in witnesses:
            self._letter('晚班领班', '林禾', reading, tag)

        pixel_oldworks.load(self, 'gate', draw, witnesses[0])
        water_receipt(self, witnesses, reading)
        request_filter_shift(self,witnesses)
        if d['damage'] and d['damage']['active']:
            if d['water'] == 0:
                for n in (*witnesses, '陈冬'):
                    self._remember(n, 'outage', '今天14时巡水记录为零，苗床断水。', self._recent(n, 'dry')[-1]['source'])
            self._check_emergency_water()

    def _check_emergency_water(self):
        d = self.data
        if d['water'] < 2:
            return
        rupture = d['damage'] and d['damage']['active']
        resolving = d['resolution'] and d['resolution'].get('cause')=='outage'
        if not rupture and not resolving:
            return
        reading = f"应急旁通已恢复，今日实测{d['water']}格。改回常规巡水。"
        self._post('水渠巡检台', reading, 'repair')
        if rupture:
            d['damage']['active'] = False
        if d['resolution'] and d['resolution'].get('cause') == 'outage':
            for n in d['resolution']['roster'].values():
                self._letter('水渠巡检台', n, reading + '这是交钥匙前复测的读数。', 'restored_water')

    def _case_for_meeting(self, name):
        p = self.people[name]
        if p['debt'] >= 2:
            return f"我自己的轮休簿上欠了{p['debt']}班。"
        if self._recent(name, 'dry'):
            return '我收到的水位记录已到红线。'
        if self._recent(name, 'broken'):
            return '给我的承诺和我自己的交班记录对不上。'
        return ''

    def _will_sign_water(self, name):
        p=self.people[name]
        if self._recent(name,'filter_witness',1) or self._recent(name,'attached_reading',1):
            return True
        warning=self._recent(name,'unresolved_water',1)[-1]
        reporter=self.data['log'][int(warning['source'][1:])-1]['from']
        recent_contact=p['contacts'].get(reporter,-4)>=self.day-2
        if reporter in self.people and (p['trust'].get(reporter,48)>=60 or (recent_contact and p['trust'].get(reporter,48)>=48)):
            return True
        e=self._action(name,'水表告警我已经收到。我继续按市政班表守岗；请一并带来署名原单，再谈交钥匙。','hold_dispatch')
        e.update(socialAction='hold_dispatch',because=warning['source'])
        return False

    def _meeting(self):
        if self.day <= self.data.get('quietDays', 0):
            return
        post_water_receipt(self)
        d = self.data
        petition = d['petition']
        signatures = []
        failures = []
        signed_accounts = {}
        for n, p in self.people.items():
            case = self._case_for_meeting(n)
            if case:
                self._move(n, COUNCIL, '下班前到换班板核对欠休和水位')
            elif self._roll(n, '取晚班表') < 25:
                self._move(n, BOARDS[ROSTER[n]['部门']], '来取晚班表')
            self._read_board(n)
            if case and p['place'] == COUNCIL:
                # 只按此人亲自收过或在换班板读到的调度单判断是否仍在续借。
                loan = p['observed_loan']
                repeated_outage = (
                    d['damage']
                    and d['damage']['active']
                    and self._recent(n, 'outage', 1)
                    and any(m['tag'] == 'damage' for m in p['memory'])
                )
                unresolved=bool(self._recent(n,'unresolved_water',1)) and self._will_sign_water(n)
                if repeated_outage or unresolved:
                    failures.append(n)
                borrowing = loan and loan['mode'] == 'extend' and self.day <= loan['end']
                if repeated_outage or unresolved or (borrowing and pixel_dissent.renew(self,n)):
                    signatures.append(n)
                    recent_readings = {m['day'] for m in p['memory']
                                       if m['tag'] == 'filter_witness' and 0 <= self.day - m['day'] <= 1}
                    complaint = ('昨夜爆管，今天巡水还是零格。' if self.day == 1 else '爆管后今天巡水仍是零格。') if repeated_outage else '先前的清滤提议没落地，今天仍只有一格或更少。' if unresolved else case
                    if unresolved and len(recent_readings) == 2:
                        complaint = '我多日到渠边核过读数。' + complaint
                    signature = self._action(n, complaint + '我把名字签在换班板的申诉页上。', 'signed')
                    signed_accounts[n] = (complaint, signature['id'])
        depts = {ROSTER[n]['部门'] for n in signatures}
        if len(signatures) < 3 or len(depts) < 2:
            if failures and len(depts)==1:
                self._post(names(signatures),'本层请愿：已交巡水记录，要求清渠或再派人复测。另一层尚未同意改班，两把钥匙继续照市政班表交。','local_petition')
            if petition and not d['resolution'] and self.day > petition['day']:
                self._post('换班板联络员', '今天未凑齐跨层续签，昨天的联名止于申诉，钥匙留在市政值班台。', 'withdraw')
                d['petition'] = None
            return
        if not petition:
            cause = 'outage' if len({ROSTER[n]['部门'] for n in failures}) >= 2 else 'loan'
            d['petition'] = {'day': self.day, 'signers': signatures, 'cause': cause,
                             'routine_water':cause=='outage' and not (d['damage'] and d['damage']['active'])}
            if cause == 'outage':
                witness = failures[0]
                account, source = signed_accounts[witness]
                request = f'{witness}签下的现场记录是“{account}”明天下午巡水前请派人清渠；若还没水，我们会提议另排泵房和水渠。'
                remedy = '请在明天14时巡水前签清渠支援单。今天18时仍按市政的班表交钥匙。'
            else:
                request = '明晚交班前请停止续借或派人还休。若仍按三班续借，明天下午我们再开会，另排泵房和水渠。'
                remedy = '现在仍按市政班表走。请在明日会议前改回一班、安排补休或保住水渠。'
            poster = self._post(names(signatures), '联名限期申诉：' + request, 'petition')
            if cause == 'outage':
                poster['because'] = source
            self._letter(signatures[0], MAYOR, '换班板有跨层联名。' + remedy)
            return
        if self.day <= petition['day'] or d['resolution']:
            return
        touched = set(signatures) & set(petition['signers'])
        if len({ROSTER[n]['部门'] for n in touched}) < 2:
            return
        roster = {}
        for station, pool in STATIONS.items():
            offers = []
            for n in pool:
                if n not in signatures:
                    continue
                p = self.people[n]
                if petition.get('routine_water') and not self._recent(n,'filter_witness',1):
                    proof = self._recent(n,'attached_reading',2)
                    days = {m['day'] for m in p['memory'] if m['tag']=='unresolved_water' and self.day-m['day']<2}
                    if not proof and len(days)<2:
                        self._action(n,'我肯联名要求复测；接管要核原单或两天报告。今夜我守原岗。','hold_dispatch')
                        continue
                if p['energy'] < 30 and p['debt']:
                    self._action(n, f'在{station}一栏只签申诉；今晚需要歇脚，不报名接钥匙。')
                    continue
                self._action(n, f"在{station}的报名栏写下自己的欠休数{p['debt']}，愿意来接钥匙。", 'offered')
                offers.append((p['debt'], n))
            if offers:
                # 公示的欠休多者优先，同数沿用原岗名单顺序。
                roster[station] = max(offers, key=lambda offer: offer[0])[1]
        if len(roster) != len(STATIONS):
            return
        text = (
            '公开决议：我们决定自行排班，脱离市政调度，今晚接管泵房和水渠。'
            + '、'.join(f'{station}交{n}' for station, n in roster.items())
            + '。钥匙在18时交接。'
        )
        e = self._post(names(signatures), text, 'resolution')
        d['resolution'] = {
            'day': self.day,
            'id': e['id'],
            'signers': signatures,
            'roster': roster,
            'cause': petition.get('cause', 'loan'),
        }
        for station, n in roster.items():
            self._letter(signatures[0], n, f'反叛者请你18时到{station}接钥匙。若自己的补休已兑现，可以拒接。', 'nomination')

    def _cover(self, n, helper):
        p = self.people[n]
        place = ROSTER[n]['地点']
        self._move(n, place, '把本岗值班簿交给到场的替班人')
        self._move(helper, place, f'替{n}接值晚班')
        self.people[helper]['shift'] = '替岗'
        proof = self._action(helper, f'翻开{place}值班簿，替{n}签收晚班。', 'cover')
        p['debt'] = max(0, p['debt'] - 1)
        p['energy'] = min(98, p['energy'] + 18)
        p['shift'] = '补休'
        p['trust'][helper] = min(100, p['trust'].get(helper, 50) + 6)
        paid = self._action(n, f"{helper}实际替岗，领到一班补休；尚欠{p['debt']}班。", 'paid')
        paid['because'] = proof['id']
        self._move(n, '下层休息室', '交出本班，歇脚补休')
        self.data['rested'].append(n)
        return proof

    def _honor_pledges(self):
        d = self.data
        all_seen = {}
        for v in d['pledges']:
            if v['due'] != self.day:
                continue
            n = v['to']
            if any(m['source'] == v['source'] for m in self.people[n]['memory']):
                all_seen[(n, v['kind'])] = v
        for (n, kind), v in all_seen.items():
            p = self.people[n]
            if v['kind'] == 'rest':
                kept = n in d['rested']
                answer = '替班人今天到了。我把这班还休勾掉了。' if kept else '今天交班却没人替我。下次能把人名也填上吗？'
            else:
                kept = p['place'] == ROSTER[n]['地点']
                if kept:
                    answer = '交班时我已经回原岗。'
                elif p['shift'] == '加班':
                    answer = '交班时我仍留在借调台。请核对今天的排班。'
                else:
                    answer = f"交班时我在{p['place']}。请核对今天的排班。"
            e = self._letter(n, MAYOR, f"你写的“{v['text']}”我看见了，{answer}", 'promise_receipt',
                             because=v['source'], promiseKept=kept, promised=kind)
            if kept:
                self._remember(n, 'kept_word', '市长给我的承诺在交班时兑现了。' + answer, e['id'])
            else:
                self._remember(n, 'broken', '我看到的承诺在本人交班时落空。', e['id'])
            trust = p['trust'].get(MAYOR, 50)
            p['trust'][MAYOR] = min(100, trust + 5) if kept else max(0, trust - 6)

    def _handoff(self):
        d = self.data
        pixel_relief_mail.expire_terms(self)
        finish_filter_shift(self)
        pixel_rest.dispatch(self)
        settle_relief(self)
        start_filter_shift(self)
        if d['support'] == 'water' and not d['support_used']:
            d['water'] = min(6, d['water'] + pixel_waterwork.work(self))
            self._letter('水渠巡检台', MAYOR, f"晚班复测蓄水{d['water']}格。", 'water')['meter'] = d['water']
            self._check_emergency_water()
        res = d['resolution']
        volunteers = {}
        if res:
            for station, n in res['roster'].items():
                corrections = [
                    m['tag']
                    for m in self.people[n]['memory']
                    if m['day'] == self.day and m['tag'] in ('recall', 'renew')
                ]
                recalled = corrections and corrections[-1] == 'recall'
                if (
                    n not in d['rested']
                    and self._recent(n, 'nomination')
                    and self._case_for_meeting(n)
                    and not recalled
                    and not (res.get('cause') == 'outage' and self._recent(n, 'restored_water', 1))
                ):
                    volunteers[station] = n
        for n in LOAN:
            p = self.people[n]
            if p['shift'] in ('补休', '替岗','复测','清渠') or n in volunteers.values():
                continue
            if p['assignment'] == 'extend' and n in d['site_crew']:
                self._move(n, '下层检修台', '晚班留台整理拆件，登记欠休')
                p['shift'] = '加班'
                p['debt'] += 1
                p['energy'] = max(10, p['energy'] - 15)
                self._action(n, f"白班点过名，晚班又留台；本人轮休簿累欠{p['debt']}班。", 'overtime')
            else:
                self._move(n, ROSTER[n]['地点'], '晚班归原岗，在本岗登记')
                p['shift'] = '原岗'
        overtime = sum(p['shift'] == '加班' for p in self.people.values())
        spares = min(3 - d['spares'], overtime // 2)
        if spares:
            d['spares'] += spares
            self._event('report', '检修台', MAYOR, f'晚班{overtime}人留台，预装了{spares}件替换件，明早点名后可直接装机。')
        if d['water'] == 0:
            d['wilted'] += 1
            harvest = next(n for n in ('周梨', '罗川', '何晓', '晚班领班') if not self.people[n]['shift'])
            self._move(harvest, '中层种植区', '摘下失水的菜叶，重记食堂领菜数')
            self._letter(harvest, MAYOR, f"今天尾渠干到收班，有一畦青菜失收。累计{d['wilted']}畦，今晚只能分半份菜。", 'harvest',
                         facilityRecord=dict(kind='harvest', count=d['wilted']))
        handed = []
        for station, operators in STATIONS.items():
            owner = '市政'
            if station in volunteers:
                n, owner = volunteers[station], '反叛者'
            else:
                # 借班、补休和在另一处接班的人不能出现在本岗点名簿。
                cover = next(
                    (
                        n
                        for n in self.people
                        if self.people[n]['shift'] == '替岗' and self.people[n]['place'] == station
                    ),
                    None,
                )
                available = [
                    n for n in operators if self.people[n]['shift'] not in ('加班', '补休', '领钥匙', '替岗', '清渠', '复测')
                ]
                n = cover or next(iter(available), None)
            if n is None:
                self._event('report', station, MAYOR, f'{station}晚班无人接钥匙，旧班暂留。')
                continue
            self._move(n, station, f'接过钥匙，照{owner}班表值守')
            self.people[n]['shift'] = '领钥匙'
            text = f'{n}在{station}接过值班钥匙，签收{owner}班表。' + ('市政当班单被退回。' if owner == '反叛者' else '')
            proof = self._action(n, text, 'received_key')
            entry = {'day': self.day, 'station': station, 'who': n, 'owner': owner, 'event': proof['id']}
            handed.append(entry)
            d['handovers'].append(entry)
        self._honor_pledges()
        summary = '；'.join(f"{r['station']}由{r['who']}照{r['owner']}班表接钥匙" for r in handed)
        self._event('report', '交班登记台', MAYOR, '18时交班实录：' + summary + '。')
        taken = {r['station'] for r in handed if r['owner'] == '反叛者'}
        if res and taken == set(STATIONS):
            d['outcome'] = {
                'won': False,
                'title': '两把钥匙换了主人',
                'text': f"第{res['day']}天的公开接管决议由{names(res['signers'])}联署。第{self.day}天18时，{summary}。两处市政派工均被退回。",
            }
        elif self.day == self.term_days:
            d['outcome'] = {'won': True, 'title': ('十二天任期届满' if self.term_days == 12 else '十天任期届满'), 'text': f'第{self.day}天18时最后交班已结算，{summary}。市政仍能调度地堡。'}
        if res and not d['outcome']:
            self._post('交班登记台', '反叛者的接管决议未能在两处同时落实。钥匙去向见实际交班记录，本日临时班表到期。', 'withdraw')
            d['resolution'] = d['petition'] = None

    def _supper(self):
        dinner=self.data['dinner']
        if not dinner or dinner['day']!=self.day or dinner['state']!='accepted':
            keep_evening_plans(self,set())
            return
        a,b,item=dinner['host'],dinner['guest'],dinner['item']
        exchange=dinner['original']==b
        present = []
        for n in (a, b):
            p = self.people[n]
            if p['shift'] in ON_DUTY or p['energy'] < 35:
                reason = f"留在{p['place']}值班" if p['shift'] in ON_DUTY else f"精力不支，留在{p['place']}休息"
                tail=f'，未交接{item}' if exchange else ''
                self._action(n, f"{reason}，没赶到中层食堂同{b if n==a else a}见面{tail}。",'missed_visit')
                continue
            self._move(n, '中层食堂', '收工后赴饭约')
            present.append(n)
        if len(present) == 2:
            if self.day == 1:
                self._talk(a, b, f'赶上了。给你留的{item}，收好。', 'supper')
            if exchange:
                receipt=self._action(b,f'到中层食堂赴约，亲手接过{a}递来的{item}。','exchange')
                self._remember(a,'exchange',f'我在中层食堂把{item}交给了{b}。',receipt['id'])
                dinner['state']='exchanged'
            else:
                receipt=self._action(b,f'如约来同{a}吃晚饭，坐的是上回留空的位子。','supper')
                self._remember(a,'supper',f'我同{b}吃了晚饭，仍替原来的饭伴留着{item}。',receipt['id'])
                dinner['state']='met'
            receipt['because']=dinner['invite']
            for n, other in ((a, b), (b, a)):
                p = self.people[n]
                p['trust'][other] = min(100, p['trust'].get(other, 48) + 5)
                p['energy'] = min(98, p['energy'] + (1 if self.data['water'] == 0 else 4))
        elif present:
            n = present[0]
            other = b if n==a else a
            outcome = (f'我把{item}留着，没交出去。' if n==a else f'我没领到{item}。') if exchange else '这次没碰上。'
            note=self._action(n,f'我在中层食堂等{other}，到散席没见到人。'+outcome,'waited_exchange')
            if n==a:
                dinner['retained']=note['id']
            dinner['state']='missed'
            letter = f'今天桌边留了空位。{item}我记着，下次再碰头。' if exchange else '今天留了空位，下次再一起吃饭。'
            self._letter(n,other,letter,'missed')
        if not present:
            dinner['state']='missed'
        keep_evening_plans(self, set(present))

    def _next_node(self):
        if self.hour == HOURS[-1]:
            return self.day + 1, HOURS[0]
        return self.day, min(h for h in (*HOURS, *shift_hours(self), *pixel_gathering.hours(self), *keepsakes.hours(self)) if h > self.hour)

    def _step(self):
        yesterday = self.day
        start = len(self.data['log'])
        self._advance_clock()
        if ('archiveLoan' not in self.data and self.starting_opening == 'formal' and
                self.day > 1 and self.minute == 9 * 60 and archive_loan.available(self, '档案值班员') and
                self._roll('档案室', '收到合影') < 16 and not self.data['outcome']):
            archive_loan.open_case(self)
        if case := self.data.get('archiveLoan'):
            archive_loan.read_relays(self, case, self.data['log'][start:])
        archive_loan.tick(self)
        if self.day != yesterday and (listener := getattr(self, 'on_morning', None)):
            listener(self)

    def _advance_clock(self):
        next_day, next_hour = self._next_node()
        departure_minute = self.minute if self.day == next_day else 0
        next_moment = pixel_delegation.when(next_day, next_hour * 60)
        replies = [m["replyAt"] for m in self.data["pending"] if "replyAt" in m]
        if self.data.get('quietDays'):
            replies.extend(r['due'] for r in self.data['delegations'] if r['status'] == 'scheduled')
        if self.data.get('quietDays') and self.day == next_day:
            quarter = (self.minute // 15 + 1) * 15
            due = min(replies, default=next_moment)
            boundary = min(next_hour * 60, quarter, due % 1440 if due < next_moment else next_hour * 60)
            if boundary < next_hour * 60 and pixel_delegation.when(self.day, boundary) < due:
                break_walk.advance(self, boundary)
                return
            if self.minute < boundary - 1:
                break_walk.advance(self, boundary - 1)
        if replies and min(replies) < next_moment:
            due = min(replies)
            self.data["day"] = due // 1440 + 1
            self.data["hour"], self.data["minuteOfHour"] = divmod(due % 1440, 60)
            pixel_delegation.deliver_due(self, due)
            for p in self.people.values():
                p["route"] = [p["route"][-1]]
            pixel_whereabouts.stamp(self)
            self._reply()
            return
        tables = pixel_gathering.plan_departure(self) if next_hour == 19 else {}
        dinner=self.data['dinner']
        reserved=(dinner['host'],dinner['guest']) if dinner and dinner['state']=='accepted' and dinner['day']==self.day else ()
        reserved += tuple(t['host'] for t in self.data['tables'] if t.get('host') and t['day']==self.day and not t['finished'])
        reserved += tuple(r['helper'] for r in self.data['relief'] if r.get('confirmedByMail')
                          and r['due']==self.day and r['status']=='signed')
        views = departure_views(self.people, reserved)
        if self.data['everydayWalks']:
            pixel_walk.prepare(self, views)
        # Mail received en route can influence arrival decisions, but cannot
        # retroactively become something a resident already knew on departure.
        if self.data['delegations']:
            pixel_delegation.deliver_due(self, pixel_delegation.when(next_day, next_hour * 60))
        for n, p in self.people.items():
            p['route'] = [p['route'][-1]]
        self.data.pop("minuteOfHour", None)
        if next_hour in (13, 15):
            # A break is not a second work shift or another chance to trigger walking encounters.
            self.data['hour'] = next_hour
            if next_hour == 13:
                keepsakes.lunch(self)
            else:
                keepsakes.decide(self)
            self._reply()
            pixel_whereabouts.stamp(self)
            return
        self._schedule_node(next_day, next_hour)
        if tables:
            pixel_gathering.meet(self, tables)
        for n, p in self.people.items():
            if p['activityNode'] != [self.day, self.hour]:
                p['activity'] = self._idle_activity(n)
                p['activityNode'] = [self.day, self.hour]
        if not self.data['outcome']:
            self._walking_encounters(views, departure_minute)
            if self.hour == 12 and self.data['residentTables']:
                pixel_gathering.visit_boards(self, BOARDS.values())
        if not self.data['outcome']:
            pixel_relief_mail.answer_peer_letters(self)
            pass_relief_letters(self)
            suggest_release(self)
        pixel_whereabouts.stamp(self)
        self._reply()
        pixel_correspondence.send_receipts(self)
        if self.hour == 16 and (listener := getattr(self, 'on_civic_meeting', None)):
            listener(self)


    def _walking_encounters(self, views, departure_minute=0):
        routes = {n: p['route'] for n, p in self.people.items()}
        # A scheduled shift has a common arrival deadline. Shorter trips
        # leave later; stationary residents keep their tile throughout.
        if self.data.get('quietDays'):
            longest = max(map(len, routes.values()))
            routes = {n: [path[0]] * (longest - len(path)) + path if len(path) > 1 else path
                      for n, path in routes.items()}
        limit = max(map(len, routes.values()))
        busy = set()
        occupied = []
        map_data = layout(self.data['mapVersion'])
        contacts = encounters(routes)
        if self.data['everydayWalks']:
            contacts = list(contacts)

        def moment(tick):
            window = min(25, self.hour * 60 - departure_minute)
            minute = self.hour * 60 - max(1, (limit - tick) * window // limit)
            return f'{minute // 60:02d}:{minute % 60:02d}'

        # A request takes time. Preserve the old rhythm of commitments while allowing
        # independent, brief exchanges elsewhere along the same journey.
        for a, b, tick, point in contacts:
            if a in busy or b in busy:
                continue
            if speak_on_walk(self, (a, b), views, moment(tick), tick, point, map_data, paths=routes):
                busy.update((a, b))
                occupied.append((tick, point))
                if len(busy) >= (4 if self.day == 1 else 2):
                    break
        if self.data['everydayWalks']:
            for a, b, tick, point in contacts:
                if a in busy or b in busy or pixel_walk.crowded(tick, point, occupied):
                    continue
                if pixel_walk.exchange(self, (a, b), views, moment(tick), tick, point, map_data, paths=routes if self.data.get('quietDays') else None):
                    busy.update((a, b))
                    occupied.append((tick, point))

    def _evening(self):
        reserved = {n for n,p in self.people.items() if p['plan'] and p['plan']['due']==self.day}
        dinner = self.data['dinner']
        if dinner and dinner['day']==self.day and dinner['state']=='accepted':
            reserved.update((dinner['host'],dinner['guest']))
        self._supper()
        pixel_walk.finish_checks(self,reserved)

    def _schedule_node(self, next_day, next_hour):
        d = self.data
        if next_day != self.day:
            d.update(day=next_day, hour=next_hour)
            if (d.get('quietDays') and self.day > d['quietDays'] and not d['damage']
                    and self._roll('泵房', '夜班管道故障') < 12 + min(d['backlog'], 8)):
                self._open_damaged_shift()
            self._morning()
            return
        d['hour'] = next_hour
        {
            9: self._work,
            12: self._lunch,
            14: self._water_round,
            16: self._meeting,
            17: lambda: start_filter_shift(self),
            19: lambda: finish_filter_shift(self),
            18: self._handoff,
            20: self._evening,
        }[self.hour]()

    def _brief(self):
        d = self.data
        if d['outcome']:
            return d['outcome']['text']
        if self.hour >= 18:
            signed = {r['station']: r for r in d['handovers'] if r['day'] == self.day}
            lines = []
            for station in STATIONS:
                receipt = signed.get(station)
                lines.append(f"{station}由{receipt['who']}照{receipt['owner']}班表值守" if receipt
                             else f"{station}本班无人签收，旧班暂留")
            text = '晚班交接已登记。' + '，'.join(lines) + '。'
            if d['petition'] and d['petition'].get('cause') == 'outage':
                text += f"联名仍在；第{self.day + 1}天14时再核水。"
            return text
        timetable = '，'.join(line for hour, line in ((14, '14时核水'), (16, '16时议班'), (18, '18时交钥匙'))
                             if self.hour < hour) + '。'
        if d['resolution'] and d['resolution'].get('cause') == 'outage':
            return '两层已联署另调泵房和水渠。18时才交钥匙，清渠班若赶得及带回复测读数，接班人会重新决定。'
        if d['resolution']:
            return '三层换班板已贴公开接管决议，18时才交两把钥匙。现在仍能更正借班、安排替岗。'
        if d['petition'] and d['petition'].get('cause') == 'outage':
            due = max(self.day, d['petition']['day'] + 1)
            return f'农场与机械部联名要求恢复供水。第{due}天14时巡水，16时按实际读数议班。可以签发清渠支援单。'
        if d['petition']:
            return '跨层联名已贴在换班板。18时看泵房和水渠谁接钥匙；下次会议前还来得及改排班。'
        if d['damage'] and d['damage']['active']:
            return f"爆管后仍在应急供水。蓄水{d['water']}/6格，检修积{d['backlog']}件。{timetable}派支援班清渠可恢复旁通。"
        if self.day == 1 and self.hour < 9 and 'machineWear' in d:
            return '两张工签留在下层检修台。先修丝杠能恢复多人开机，先修回位阀能保住午后的一格水。9时点名前可到检修台改签顺序。'
        if self.day == 1 and self.hour < 9:
            return '下层修泵、中层种植、上层管线路和记录。今天检修台想借林禾等人一班，约好晚班归建。9时点名，14时看水表，18时交钥匙。'
        job = self.today_work()[0]
        work = '9时点名' if self.hour < 9 else '白班点名已结束'
        morning = next((e for e in reversed(d['log']) if e['day'] == self.day and e.get('facilityRecord',{}).get('kind') == 'roll'),None) if self.hour >= 9 else None
        if morning and morning.get('repairs'):
            closed = '、'.join(f"{lot['job'] or '未分项工件'}{lot['count']}件" for lot in morning['repairs'])
            return f"白班实际验收{closed}。检修还积{d['backlog']}件，蓄水{d['water']}/6格。{timetable}"
        task = f"今天验收{job}。检修还积{d['backlog']}件" if d['backlog'] else '工件架已清空，当前无件待修'
        return f"{task}，蓄水{d['water']}/6格。{work}，{timetable}"

    def act(self, command, *, perspective=None):
        d = self.data
        if d['outcome']:
            raise ValueError('本次任期已结束。')
        kind = command.get('type')
        if kind == 'advance':
            target = command.get('target', 'step')
            if target == 'incident' and d.get('quietDays'):
                while not d['outcome']:
                    offset = len(d['log'])
                    self._step()
                    if self.day > d['quietDays'] and any(
                        visible_to_mayor(e) and (e.get('tag') in ('damage','dry','petition','resolution') or
                                                (e.get('meter', 6) <= 2))
                        for e in d['log'][offset:]
                    ):
                        break
                return self.snapshot()
            if target not in ('step', 'shift', 'day', 'quarter'):
                raise ValueError('没有这个时间节点。')
            if 'photo' in d:
                pixel_photo.advance(self,target,BOARDS)
                return self.snapshot()
            start = self.day
            shift_day = start + (self.minute >= 18 * 60)
            offset = len(d['log'])
            self._step()
            if (target == 'step' and self.starting_opening == 'archive' and perspective == 'mayor'
                    and not command.get('follow')):
                while (self.day == start and not d['outcome']
                       and not (self.day == 1 and self.minute in (705, 945))
                       and not any(e['to'] == MAYOR and (e.get('archiveAct') or e.get('replyTo'))
                                   for e in d['log'][offset:])):
                    self._step()
                return self.snapshot()
            if target == 'step' and d.get('quietDays'):
                watch = command.get('follow')
                def noteworthy(e):
                    if perspective == 'mayor' and not visible_to_mayor(e):
                        return False
                    return (watch in (e['from'], e['to']) if watch else
                            visible_to_mayor(e) if perspective == 'mayor' else True)
                while not d['outcome'] and self.day == start and not any(noteworthy(e) for e in d['log'][offset:]):
                    self._step()
                return self.snapshot()
            while (target == 'step' and perspective == 'mayor' and self.hour in (13, 15)
                   and not any(visible_to_mayor(e) for e in d['log'][offset:])):
                self._step()
            while not d['outcome'] and (
                (target == 'shift' and (self.day, self.minute) < (shift_day, 18 * 60)) or (target == 'day' and self.day == start)
            ):
                self._step()
        elif kind == 'prioritize':
            pixel_jobs.pin(self, command.get('source'), command.get('forDay'))
        elif kind == 'order':
            self._order(command.get('id'))
        elif kind in ('letter', 'notice'):
            text = command.get('text')
            if not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
                raise ValueError('请输入1至2000字。')
            if kind == 'letter':
                n = command.get('to')
                if n not in self.people:
                    raise ValueError('没有这位居民。')
                thread = {}
                if 'replyTo' in command:
                    parent = pixel_correspondence.addressed_letter(self, n, command['replyTo'])
                    thread['replyTo'] = parent['id']
                chain = pixel_correspondence.history(self, n, parent) if thread else []
                request = pixel_delegation.thread_request(text, n, self.day, chain)
                if request is None:
                    request = pixel_delegation.parse_request(text, n, self.day)
                if 'mailDeadline' in command:
                    due = command['mailDeadline']
                    if (type(due) is not int or not request or request.get('deadline') != due
                            or due not in [opt['due'] for opt in pixel_delegation.deadlines(self.day, self.hour, self.term_days)]):
                        raise ValueError('这个投信期限已经过去或与信上日期不符，请重新选一次。')
                e = self._letter(MAYOR, n, text, **thread)
                message = {'to': n, 'text': text, 'source': e['id'], 'delegation': request, **thread}
                if "workIntake" in d:
                    person = self.people[n]
                    busy = person["shift"] in ON_DUTY or (n in d["site_crew"] and self.hour < 18)
                    delay = 15 * (1 + int(busy) + int(person["energy"] < 45))
                    minute = self.minute + delay
                    day = self.day
                    if minute > 20 * 60:
                        day += 1
                        minute = 8 * 60 + delay
                    message["replyAt"] = pixel_delegation.when(day, minute)
                d['pending'].append(message)
                if request is None:
                    self._promise(text, e['id'], private=n)
                if "photo" in d:
                    self._reply()
            else:
                target = command.get('postedAt', '三层换班板')
                if target not in ('三层换班板', *BOARDS.values()):
                    raise ValueError('请选择一处换班板或三层同时张贴。')
                spoken = pixel_gathering.invitation_in_text(self, text)
                table = None
                if 'gathering' in command or spoken:
                    table = pixel_gathering.validate(self, command.get('gathering', spoken))
                    if spoken and table != spoken:
                        raise ValueError('正文里约的时间或地点与所选晚桌不同，请核对后张贴。')
                body = text if table is None or spoken else f"第{table['day']}天19:00，{table['place']}碰头。{text}"
                e = self._post(MAYOR, body, 'notice')
                if table:
                    pixel_gathering.register(self, table, e, text)
                if target != '三层换班板':
                    e.update(postedAt=target, to=target)
                if 'archiveLoan' in d and re.search(r'合影|照片|原件', text):
                    e['archiveAct'] = 'clarification'
                self._promise(text, e['id'])
        else:
            raise ValueError('未知任期操作。')
        return self.snapshot()

    def snapshot(self):
        d = self.data
        log = d['log']
        public = []
        for n, p in self.people.items():
            role = ROSTER[n]
            public.append(
                {
                    'name': n,
                    'role': role['岗位'],
                    'dept': role['部门'],
                    'place': p['place'],
                    'floor': floor_at(n, p['place']),
                    'activity': p['activity'],
                    'position': p['route'][-1],
                    'route': p['route'],
                }
            )
        shift_day = self.day + (self.hour >= 18)
        next_shift = None if d['outcome'] else {'day': shift_day, 'minute': 18 * 60}
        briefing = pixel_photo.brief(self) if "photo" in d else self._brief()
        if d.get('quietDays') and self.day <= d['quietDays']:
            briefing = ('点一位居民，看看他在哪里工作。点「一步」观察交班，或直接等到突发事件。' if self.day == 1
                        else '今天试着给一位居民写信，再推进时间看回信。也可以继续旁观。') + briefing
        if self.hour < 9 and any(p['assignment'] for p in self.people.values()):
            briefing += f"现行借班单到第{d['loan_end']}天晚班。"
        if self.starting_opening == 'archive':
            if d['outcome']:
                briefing = '本次交班已结束。翻开秘闻看居民的经过，或回溯到你发出某条决定之前。'
            elif self.day == 1 and self.time == '11:45':
                briefing = '午休快到了。档案值班员会在午休安排这件事，现在仍可以交代保管办法。'
            elif self.day == 1 and self.time == '15:45':
                briefing = '还有一刻钟就到安排外借的截止时间。你仍可写信追问或要求归还，18:00 收清点信。'
            elif self.day == 1 and self.hour < 12:
                briefing = '你是市长。明晚交班前，试着弄清谁见过原件、原件有没有按约保管。现在你可以下指令、回信，或等消息。'
            elif self.day == 1:
                briefing = '18:00 清点原件。你可以写信问当事人，也可以让居民自行安排。'
            else:
                briefing = '今天是最后一天。你可以追问昨天的事、公开澄清，或等到 18:00 结案。'
        backend = '本地居民规则 · 私信可用' + self.model_label if self.responder else '本地居民规则 · 私信按本人经历答复'
        if self.responder and d['reply_backend']:
            backend = '本地居民规则 · 最近私信回信使用' + d['reply_backend']
        return deepcopy(
            {
                'mode': 'campaign',
                'mailDeadlines': pixel_delegation.deadlines(self.day, self.hour, self.term_days),
                'placeAliases': ALIASES,
                'opening': self.opening,
                'startingOpening': self.starting_opening, 'termDays': self.term_days,
                'map': layout(d['mapVersion']),
                'seed': d['seed'],
                'profiles': d.get('profiles', 'classic'),
                'day': self.day,
                'time': self.time,
                'minute': self.minute,
                'people': public,
                'events': sorted(log, key=lambda e: (e['day'], e['time'])),
                'inbox': [e for e in log if e['to'] == MAYOR],
                'board': [e for e in log if e['kind'] == 'notice'],
                'orders': self._orders(),
                'proposals': proposal_rows(self),
                'outcome': d['outcome'],
                'briefing': briefing,
                'deskLead': None if self.starting_opening == 'archive' or 'photo' in d else morning_lead(self, self.today_work()[0]),
                'backend': backend,
                'nextShift': next_shift,
                'awaitingPhotoChoice': 'photo' in d and not d['photo'].get('filing') and (not d['photo']['venue'] or self.hour == 18),
            }
        )

    def dump(self):
        return deepcopy(self.data)

    @classmethod
    def restore(cls, state, *, everyday_walks=None):
        if state.get('version') not in (1, 2) or set(state.get('people', ())) != set(ROSTER):
            raise ValueError('未能辨认十天任期存档。')
        game = cls.__new__(cls)
        game.responder = None
        game.decider = None
        game.model_label = "本机模型"
        game.data = deepcopy(state)
        game.data['version'] = 2
        if game.starting_opening == 'archive':
            game.data['termDays'] = 2
        if ('photo' in game.data and game.day == 1 and game.data.get('outcome')
                and 'filing' not in game.data['photo'] and 'paper' in game.data['photo']):
            published = next((e for e in game.data['log'] if e.get('photo') == 'published'), None)
            if published:
                published.setdefault('signers', list(game.data['photo']['signed']))
            game.data['photo']['filing'] = 'post' if published else 'file'
            game.data['outcome'] = None
        game.data.setdefault('mapVersion', 1)
        pixel_jobs.initialize(game.data)
        game.data.setdefault('relief', [])
        game.data.setdefault('delegations', [])
        game.data.setdefault('tables', [])
        game.data.setdefault('residentTables', False)
        game.data.setdefault('negotiatedRelief', False)
        game.data.setdefault('peerRelief', False)
        game.data.setdefault('everydayWalks', False)
        if everyday_walks is not None:
            game.data['everydayWalks'] = bool(everyday_walks)
        game.data.setdefault('damage', None)
        game.data.setdefault('workshop', [])
        game.data.setdefault('custody', None)
        if 'dinner' not in game.data:
            game.data['dinner']=None
            # 老存档继续遵守实际已经寄出的本日饭约。原轮值表仅用于识别旧物品。
            if game.day<=len(SUPPERS):
                a,b,obj=SUPPERS[game.day-1]
                mails=[m for m in game.people[b]['memory'] if m['tag']=='meal' and m['day']==game.day and obj in m['text']]
                if mails:
                    d=dict(host=a,guest=b,original=b,item=obj,day=game.day,state='accepted',invite=mails[-1]['source'])
                    if game.hour>=20:
                        waiting=[m for m in game.people[a]['memory'] if m['day']==game.day and m['tag'] in ('waited_exchange','sent:missed')]
                        d['state']='missed' if waiting else 'exchanged'
                        if waiting:d['retained']=waiting[-1]['source']
                    game.data['dinner']=d
        for n,p in game.people.items():
            for m in p['memory']:
                if 'basis' not in m:
                    annotate_memory(m,game.data['log'][int(m['source'][1:])-1],n)
        game._initialize_residents()
        pixel_whereabouts.stamp(game, old_save=True)
        return game
