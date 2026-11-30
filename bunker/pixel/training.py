"""A pupil can bring a signed solo check to the next lesson and explain what she learned."""
import re

from bunker.pixel.society import requested_day
from bunker.pixel.waterwork import CREW, MIN_ENERGY


MENTOR, PUPIL = '季师傅', '阿岚'
BENCH, PUMP = '下层工具间', '下层泵房'
LEGACY = re.compile(r'用季师傅教的刻线校准表针，销掉一件(.+?)工单')
CLASS_COST = 12


def _event(game, source):
    return game.data['log'][int(source[1:]) - 1]


def _qualified(game, name):
    """A signed blind trial or the pupil's older, individually witnessed course."""
    lessons = []
    for m in reversed(game.people[name]['memory']):
        if m['tag'] == 'training_pass':
            return _event(game, m['source'])
        if name == PUPIL and m['tag'] == 'training':
            entry = _event(game, m['source'])
            if entry.get('trainingAction') == 'qualify':
                return entry
            lessons.append(entry)
    # Legacy notebooks predate structured qualification. Only this pupil had
    # the old apprenticeship, which required two personally attended lessons.
    if name == PUPIL and len(lessons) >= 2 and game.data['training'] >= 2:
        return lessons[0]
    return None


def _unavailable(game, name):
    p = game.people[name]
    if name in game.data['site_crew']:
        return f'{name}已在检修台点名'
    if p['shift'] not in ('', '原岗'):
        return f"{name}本班在{p['shift']}"
    if p['energy'] < MIN_ENERGY:
        return f"{name}精力{p['energy']}，低于{MIN_ENERGY}"
    return ''


def lunch_plan(game):
    """Plan with the morning's actual attendance. No one signs or learns yet."""
    pair_busy = next((why for n in (MENTOR, PUPIL) if (why := _unavailable(game, n))), '')
    plan = dict(ordinary=not pair_busy, staff=(), reason=pair_busy)
    if pair_busy:
        return plan
    reason = next((why for n in CREW if (why := _unavailable(game, n))), '')
    if reason:
        return dict(plan, reason=reason)
    prior, _ = latest_check(game, game.people[PUPIL])
    if prior:
        choices = [n for n in CREW if not _qualified(game, n)]
        if not choices:
            return dict(plan, reason='两位替班员都已签过盲校，等真实工单')
        operator = max(choices, key=lambda n: game.people[n]['energy'])
        coach = PUPIL
    else:
        if _qualified(game, PUPIL):
            return dict(plan, reason='学徒已通过校验，还在等第一张独立复测单')
        operator, coach = PUPIL, MENTOR
    reader = next(n for n in CREW if n != operator) if prior else CREW[1]
    return dict(plan, staff=CREW, operator=operator, coach=coach, reader=reader, prior=prior)


def order_label(game):
    plan = lunch_plan(game)
    if plan['reason']:
        return f"师徒实习 · 预计不能开支援课（{plan['reason']}，12时核岗）"
    return f"师徒实习 · 12时{plan['coach']}带{plan['operator']}盲校，" f"{'、'.join(CREW)}到场各耗{CLASS_COST}精力，用当日支援班"


def supported_lesson(game, plan):
    order = next(
        (e for e in reversed(game.data['log']) if e['day'] == game.day and e.get('supportOrder') == 'teach'),
        {},
    )
    if not plan['staff']:
        game._letter(
            '市政排班室',
            '市长',
            f"{plan['reason']}。盲校班未开，支援名额仍可改派。",
            'training_dispatch',
            trainingAction='cancelled',
            because=order.get('id'),
        )
        return
    operator, coach, reader = plan['operator'], plan['coach'], plan['reader']
    setter = next(n for n in CREW if n != reader) if operator == PUPIL else MENTOR
    duties = {
        setter: '封好试压手泵的参考读数，拨偏待校表针',
        operator: '给盲表校零，接上手泵报出压力',
        reader: '收取报数，拆封核对原值',
        coach: f'守在盲校台指导{operator}',
    }
    # Each worker signs after their part. The envelope is sealed before the
    # operator gives a reading, regardless of the ordering of the crew roster.
    work = {}
    for n in (setter, coach, operator, reader):
        duty = duties[n]
        game._move(n, BENCH, duty)
        if n not in CREW:
            continue
        before = game.people[n]['energy']
        game.people[n]['energy'] -= CLASS_COST
        e = game._action(n, f"在工具间签了到，{duty}。精力从{before}降到{before-CLASS_COST}。", 'training_staff')
        e.update(trainingAction='staff', because=order.get('id'))
        work[n] = e['id']
    text = f'{setter}把试压手泵的参考读数封好。{coach}带{operator}上盲校台，{operator}独自调零、接泵报压。' f'{reader}当面开封对上原值，签了复核栏。'
    exam = game._action(reader, text, 'training_witness')
    exam.update(
        trainingAction='blind_check',
        setter=setter,
        coach=coach,
        operator=operator,
        reader=reader,
        because=work[reader],
        work=work,
    )
    if plan['prior']:
        exam['qualification'] = plan['prior']['id']
    for n in (MENTOR, PUPIL, *CREW):
        if n != reader:
            game._remember(n, 'training_pass' if n == operator else 'training_witness', text, exam['id'])
    game.data['support_used'] = True
    game._letter(
        reader,
        '市长',
        text + '这张是实习签，不占维修件数。',
        'training_dispatch',
        trainingAction='dispatch',
        because=exam['id'],
    )


def latest_check(game, person, day=None):
    for m in reversed(person['memory']):
        if m['tag'] != 'repair' or day is not None and m['day'] != day:
            continue
        original = game.data['log'][int(m['source'][1:]) - 1]
        if original.get('trainingAction') == 'verified':
            return original, original['trainingJob']
        match = LEGACY.search(m['text'])
        if match:
            return original, match[1]
    return None, None


def teach(game):
    pupil = game.people[PUPIL]
    previous = [n for n in pupil['memory'] if n['tag'] == 'training']
    game.data['training'] += 1
    receipt, job = latest_check(game, pupil)
    if receipt:
        shown = any(
            m['tag'] == 'training_present'
            and game.data['log'][int(m['source'][1:]) - 1].get('because') == receipt['id']
            for m in pupil['memory']
        )
        if not shown:
            display = game._talk(
                PUPIL, MENTOR, f"这张是我第{receipt['day']}天自己签的{job}工单。你看我的复测栏。", 'training_present'
            )
            display.update(because=receipt['id'], trainingAction='present', trainingJob=job)
            reply = game._talk(MENTOR, PUPIL, f'{job}这一张你已经自己验过。我今天看你复测，下一张你来签。', 'training')
            reply.update(because=display['id'], trainingAction='review')
            pupil['trust'][MENTOR] = min(100, pupil['trust'].get(MENTOR, 50) + 2)
            return
    if not previous:
        game._talk(MENTOR, PUPIL, '针回到零再松手。这个表你自己校一次，晚班就能带出去用。', 'training')
    elif len(previous) == 1 and not _qualified(game, PUPIL):
        result = game._action(PUPIL, '按上次记的零线校正备用表，再拨开表针重试了一遍。', 'training_trial')
        result['because'] = previous[-1]['source']
        game._talk(MENTOR, PUPIL, '这遍是你自己校回来的。有泵压复测单时，你可以自己签读数。', 'training').update(
            because=result['id'], trainingAction='qualify'
        )
    else:
        # With no new receipt to review, the workshop stays quiet.
        game._move(PUPIL, BENCH, '自己给备用表校零，等下一张复测单')
        game._move(MENTOR, BENCH, '整理工具，让学徒独自复核')
        return
    pupil['trust'][MENTOR] = min(100, pupil['trust'].get(MENTOR, 50) + 4)


def independent_check(game, job):
    if not game.data['backlog']:
        return 0
    # A calibrated pressure gauge verifies hydraulic work. Electrical contacts
    # require their own inspection and can use a lamp the residents repaired.
    if any(word in job for word in ('灯', '照明')):
        return 0
    qualified = []
    for n in (*CREW, PUPIL):
        if n in game.data['site_crew'] or game.people[n]['shift'] not in ('', '原岗'):
            continue
        permit = _qualified(game, n)
        if not permit:
            continue
        if n in CREW and (
            permit['day'] >= game.day
            or _unavailable(game, n)
            or game.data['support'] == 'water'
            and not game.data['support_used']
        ):
            continue
        last, _ = latest_check(game, game.people[n])
        # A newly signed colleague takes their first later work ticket. Then
        # the ordinary pupil leads again, with trained colleagues as backups.
        priority = 0 if n in CREW and not last else 1 if n == PUPIL else 2
        qualified.append((priority, n, permit))
    if not qualified:
        return 0
    _, name, permit = min(qualified, key=lambda row: row[0])
    game._move(name, PUMP, '独立校表，登记修复后的泵压复测')
    check = game._action(name, f'校零后复测{job}这一件的泵压，读数稳定，亲手签了验收栏。', 'repair')
    check.update(trainingAction='verified', trainingJob=job, because=permit['id'],
                 facilityRecord=dict(kind='verified', count=game.data['backlog'] - 1))
    return 1


def query(game, name, text):
    if not re.search(r'开封|报压|参考读数|盲校|盲表|校表|校零|压力表|支援课|学徒|带徒弟|师徒|培训|实习|学会|独立(?:验|销|签|复测)|销(?:了|过).*工单', text):
        return None
    if not re.search(r'[？?]|能不能|怎么样|做过|教了什么|学了什么|学会|哪一|亲眼|亲自', text):
        return None
    p = game.people[name]
    day = requested_day(text, game.day)
    named = [n for n in game.people if n in text and n != name]
    exams = [
        _event(game, m['source'])
        for m in reversed(p['memory'])
        if m['tag'] in ('training_witness', 'training_pass') and (day is None or m['day'] == day)
    ]
    asks_for_ticket = re.search(r'工单|泵房.*(?:签|复测|接单)', text)
    names_blind_trial = re.search(r'盲校|盲表|支援课|开封|报压|参考读数', text)
    asks_about_class = re.search(r'培训|实习|师徒|校表课|校零课', text)
    if not asks_for_ticket and (names_blind_trial or exams and asks_about_class):
        other_exam = None
        for exam in exams:
            if all(n in exam['text'] for n in named):
                answer = f"第{exam['day']}天{exam['time']}我在工具间。{exam['text']}"
                if re.search(r'下次|以后|将来|明天', text) and re.search(r'带别人|带徒|教别人|当师傅|当教练',text):
                    answer += '我能确认的就是这次盲校。下次谁到场带班，还要等实习班的安排和实际验收。'
                return answer, exam['id']
            if other_exam is None:
                other_exam = exam
        if other_exam:
            absent = '、'.join(n for n in named if n not in other_exam['text'])
            return (f"我见过的第{other_exam['day']}天这张盲校签上没有{absent}。" f"{other_exam['text']}"), other_exam['id']
        return '我手里没有在工具间亲历这次盲校的记录。', None
    if not named or name in text:
        check, job = latest_check(game, p, day)
        if check:
            return f"第{check['day']}天{check['time']}我自己签过{job}的复测。", check['id']
        if exams and day is None:
            passed = next((e for e in exams if e['operator'] == name), None)
            if passed:
                return (
                    (
                        f"第{passed['day']}天我自己通过了{passed['coach']}带的盲校，{passed['reader']}复核。"
                        "还没有我在泵房实际签过的验收单。"
                    ),
                    passed['id'],
                )
            e = exams[0]
            return f"我在第{e['day']}天见证过这张实习签。{e['text']}我还没有独立签过泵房验收单。", e['id']
    notes = [m for m in p['memory'] if m['tag'] == 'training_present']
    for note in reversed(notes):
        original = game.data['log'][int(note['source'][1:]) - 1]
        check = game.data['log'][int(original['because'][1:]) - 1]
        if (not named or PUPIL in named) and (day is None or check['day'] == day):
            return (
                (
                    f"阿岚第{check['day']}天签了{original['trainingJob']}。她第{original['day']}天"
                    f"在工具间把签单拿给我看；我看到的是签单。"
                ),
                original['id'],
            )
    if day is not None and re.search(r'销|签|独立|复测', text):
        return f'关于第{day}天这次独立复测的工单，我手里没有可核对的记录。', None
    lessons = [m for m in p['memory'] if m['tag'] == 'training' and (day is None or m['day'] == day)]
    if lessons:
        last = lessons[-1]
        return f"第{last['day']}天在工具间上过实习班。我记得：{last['text']}", last['source']
    return '我手里没有这堂实习或独立复测的现场记录。', None
