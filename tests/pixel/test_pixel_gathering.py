import json
import unittest

from bunker.pixel.campaign import Campaign


def post(game, place='中层食堂', day=1, board='下层换班板'):
    game.act(dict(type='notice', text='来听听夜班的人怎么交钥匙。', postedAt=board,
                  gathering=dict(place=place, day=day)))


def until(game, day, hour):
    while (game.day, game.hour) < (day, hour) and not game.data['outcome']:
        game.act(dict(type='advance', target='step'))


class OpenTables(unittest.TestCase):
    def test_attendance_requires_a_personal_invitation_and_a_real_arrival(self):
        game = Campaign(18, opening='routine')
        control = Campaign.restore(game.dump())
        post(game)
        control.act(dict(type='notice', text='来听听夜班的人怎么交钥匙。', postedAt='下层换班板'))
        until(game, 1, 18)
        fork = Campaign.restore(json.loads(json.dumps(game.dump())))
        for run in (game, fork):
            until(run, 1, 19)
            self.assertEqual(run.hour, 19)
            arrivals = [e for e in run.data['log'] if e.get('tableAction') == 'arrive']
            self.assertTrue(arrivals)
            for entry in arrivals:
                p = run.people[entry['from']]
                self.assertEqual(p['place'], '中层食堂')
                self.assertNotIn(p['shift'], ('领钥匙', '替岗', '加班'))
                self.assertTrue(any(n['source'] == entry['because'] for n in p['memory']))
            self.assertLess(len(arrivals), len(run.people))
        self.assertEqual(game.dump(), fork.dump())
        until(control, 1, 20)
        self.assertFalse(any(e.get('tableAction') for e in control.data['log']))

    def test_last_playable_evening_depends_on_the_length_of_the_term(self):
        g = Campaign(18, opening='formal')
        g.data.update(day=10, hour=8)
        post(g, day=11)
        self.assertEqual(g.data['tables'][-1]['day'], 11)
        g.data['day'] = 11
        with self.assertRaises(ValueError):
            post(g, day=12)

    def test_invalid_or_duplicate_table_does_not_publish_a_notice(self):
        g = Campaign(18)
        post(g)
        for place, day in [('中层食堂',1),('市长办公室',1),('下层工具间',10),('下层工具间',True)]:
            old = g.dump()
            with self.assertRaises(ValueError):
                post(g, place, day)
            self.assertEqual(old, g.dump())
        until(g,1,19)
        with self.assertRaises(ValueError):
            post(g, '下层工具间',1)

    def test_overheard_invitations_do_not_turn_absentees_into_eyewitnesses(self):
        from bunker.pixel.perspective import mayor_view
        game = Campaign(8, opening='routine')
        post(game)
        until(game, 1, 19)
        log = game.data['log']
        sheet = next(e for e in log if e.get('tableAction') == 'sheet')
        discussion = next(e for e in log if e.get('tableAction') == 'account')
        relay_arrival = next(e for e in log if e.get('tableAction') == 'arrive' and e['because'] != sheet['because'])
        self.assertNotEqual(relay_arrival['because'], sheet['because'])
        self.assertEqual(set(sheet['signers']), set(discussion['audience']))
        self.assertTrue(any(e.get('because') == sheet['id'] and e['to'] == '市长' for e in log))
        projected = mayor_view(game.snapshot())
        self.assertFalse(any(e.get('tableAction') for e in projected['events']))
        self.assertTrue(any(e['to'] == '市长' and '签到页' in e['text'] for e in projected['events']))
        outsider = next(n for n in game.people if n not in sheet['signers'])
        for name in (outsider, sheet['signers'][0]):
            game.act(dict(type='letter', to=name, text='今天的碰头有谁到场？'))
        game.act(dict(type='advance'))
        answers = {e['from']: e for e in game.snapshot()['inbox'][-2:]}
        self.assertEqual(answers[sheet['signers'][0]]['because'], sheet['id'])
        self.assertNotIn('、'.join(sheet['signers']), answers[outsider]['text'])
        for listener in discussion['audience']:
            if listener != discussion['from']:
                self.assertEqual(game.people[listener]['contacts'][discussion['from']], 1)

    def test_two_tables_cannot_record_one_person_attending_both(self):
        g = Campaign(8)
        post(g, place='中层食堂', board='三层换班板')
        post(g, place='下层工具间', board='三层换班板')
        until(g, 1, 19)
        arrivals = [e['from'] for e in g.data['log'] if e.get('tableAction') == 'arrive']
        self.assertGreater(len(arrivals), 2)
        self.assertEqual(len(arrivals), len(set(arrivals)))

    def test_plain_poster_can_invite_but_reported_or_cancelled_speech_cannot(self):
        for text in ('大家今晚七点来中层食堂碰头，带上自己的晚班记录。',
                     '邀请大家明天19:00在上层资料室见面。', '今天晚七点请到中层食堂碰头，想核实三部门同意检修借几班。'):
            g = Campaign(8)
            g.act(dict(type='notice', text=text))
            self.assertEqual(len(g.data['tables']), 1)
            self.assertEqual(g.snapshot()['board'][-1]['text'], text)
        for text in ('据说大家今晚七点来中层食堂碰头。', '今晚七点不要来中层食堂碰头。',
                     '有人问“明天19:00在上层资料室见面？”', '欢迎大家来中层食堂。'):
            g = Campaign(8)
            g.act(dict(type='notice', text=text))
            self.assertFalse(g.data['tables'])
            self.assertEqual(g.snapshot()['board'][-1]['text'], text)

    def test_the_evening_conversation_answers_the_agenda_and_marks_missing_evidence(self):
        for topic, relevant, unrelated in [('下工后哪处灯最暗？', '灯', '续借'),
                                           ('大家知道借班后钥匙该怎么交吗？', '钥匙', '灯最暗')]:
            g = Campaign(8, opening='routine')
            g.act(dict(type='notice', text=topic, postedAt='下层换班板', gathering=dict(place='中层食堂',day=1)))
            until(g,1,19)
            conversation = [e for e in g.data['log'] if e.get('tableAction') in ('account','response')]
            self.assertGreaterEqual(len(conversation), 2)
            self.assertIn(relevant, conversation[0]['text'])
            self.assertNotIn(unrelated, conversation[0]['text'])
            for e in conversation:
                self.assertIn(e['from'], e['audience'])
                self.assertEqual(g.people[e['from']]['place'], e['place'])
            if '最暗' in topic:
                self.assertIn('没', conversation[0]['text'])

    def test_seeing_a_poster_and_receiving_the_invitation_are_distinct_after_attending(self):
        g = Campaign(8)
        post(g)
        until(g,1,19)
        for name in ('雪莉','卢青','顾言'):
            g.act(dict(type='letter',to=name,text='你是亲眼看见碰头通告的吗，还是别人托话？谁告诉你的？'))
        g.act(dict(type='advance'))
        answers = {e['from']:e for e in g.snapshot()['inbox'][-3:]}
        self.assertIn('私信', answers['雪莉']['text'])
        self.assertIn('下层换班板', answers['卢青']['text'])
        self.assertIn('亲眼', answers['卢青']['text'])
        self.assertIn('没有', answers['顾言']['text'])
        for e in answers.values():
            self.assertNotIn('晚桌签到', e['text'])

    def test_silent_people_still_attend_and_never_speak_for_each_other(self):
        g = Campaign(8)
        g.act(dict(type='letter',to='顾言',text='第三人的私事是蓝铜扣。'))
        post(g)
        def silent(messages, seed):
            self.assertNotIn('蓝铜扣',json.dumps(messages,ensure_ascii=False))
            return '先听别人说'
        g.decider = silent
        until(g,1,19)
        actions = [e['tableAction'] for e in g.data['log'] if 'tableAction' in e]
        self.assertIn('sheet', actions)
        self.assertEqual(actions.count('choice'),2)
        self.assertNotIn('account', actions)
        self.assertNotIn('response', actions)

    def test_can_ask_about_a_choice_that_was_recorded_before_the_walk(self):
        g = Campaign(8)
        post(g)
        until(g,1,19)
        rows = [e for e in g.data['log'] if e.get('tableAction') == 'attendance_choice']
        self.assertTrue(rows)
        for row in rows:
            self.assertIn(row['because'], [m['source'] for m in g.people[row['from']]['memory']])
            self.assertIn('出发前',row['text'])
            self.assertIn('energy',row['considered'])
        missed = next(e for e in rows if not e['attending'])
        name = missed['from']
        g.act(dict(type='letter',to=name,text='你为什么没去今天的碰头？'))
        g.act(dict(type='advance'))
        reply = g.snapshot()['inbox'][-1]
        self.assertEqual(reply.get('because'),missed['id'])
        self.assertIn(missed['text'],reply['text'])

    def test_resident_posts_only_their_own_work_on_the_board_they_really_visit(self):
        g = Campaign(18, map_version=3)
        until(g, 8, 12)
        table = next(t for t in g.data['tables'] if t.get('host') == '卢青')
        poster = g.data['log'][int(table['source'][1:]) - 1]
        self.assertEqual(poster['from'], '卢青')
        self.assertEqual(poster['postedAt'], g.people['卢青']['place'])
        self.assertNotEqual(g.people['卢青']['route'][0], g.people['卢青']['route'][-1])
        self.assertIn('不同量程表盘', poster['text'])
        review = g.data['log'][int(g.people['卢青']['pursuit']['revised'][1:]) - 1]
        feedback = g.data['log'][int(review['because'][1:]) - 1]
        self.assertEqual(feedback['to'], '卢青')
        self.assertNotIn(feedback['from'], poster['text'])
        self.assertNotIn(feedback['text'], poster['text'])
        self.assertNotIn('because', poster)
        until(g, 10, 18)
        self.assertEqual(sum(t.get('sample') == table['sample'] for t in g.data['tables']), 1)

    def test_old_saves_preserve_the_original_evening_schedule(self):
        g = Campaign(18, map_version=3)
        until(g, 8, 9)
        old = g.dump()
        old.pop('residentTables', None)
        restored = Campaign.restore(old)
        until(restored, 8, 20)
        self.assertFalse(any(t.get('host') for t in restored.data['tables']))

    def test_a_real_shift_changes_who_takes_and_tries_the_same_hosts_sample(self):
        g = Campaign(9, map_version=3)
        until(g, 7, 8)
        saved = g.dump()
        for order, learner in ((None, '顾言'), ('extend', '童宁')):
            with self.subTest(order=order):
                branch = Campaign.restore(saved)
                if order:
                    branch.act({'type': 'order', 'id': order})
                until(branch, 7, 19)
                table = next(t for t in branch.data['tables'] if t.get('host') == '林澈' and t['day'] == 7)
                take = next(
                    e for e in branch.data['log'] if e.get('tableAction') == 'take_sample' and e['day'] == 7
                )
                self.assertEqual((take['from'], take['to']), (learner, '林澈'))
                demo = branch.data['log'][int(take['because'][1:]) - 1]
                self.assertEqual((demo['because'], demo['from']), (table['sample'], '林澈'))
                sheet = branch.data['log'][int(demo['sheet'][1:]) - 1]
                self.assertIn(learner, sheet['signers'])
                for n in branch.people:
                    self.assertEqual(
                        any(m['source'] == demo['id'] for m in branch.people[n]['memory']), n in sheet['signers']
                    )
                restored = Campaign.restore(branch.dump())
                until(branch, 8, 14)
                until(restored, 8, 14)
                self.assertEqual(branch.dump(), restored.dump())
                applied = [
                    e
                    for e in branch.data['log']
                    if e.get('tableAction') == 'use_sample' and e.get('because') == take['id']
                ]
                self.assertEqual(len(applied), int(order is None))
                if applied:
                    self.assertEqual(applied[0]['place'], '上层登记台')
                    self.assertIn(demo['technique'], applied[0]['text'])
                    receipt = next(
                        e
                        for e in branch.data['log']
                        if e.get('because') == applied[0]['id'] and e['kind'] == 'letter'
                    )
                    self.assertEqual((receipt['from'], receipt['to']), ('顾言', '林澈'))
                    knows = [
                        n
                        for n, p in branch.people.items()
                        if any(m['source'] == receipt['id'] for m in p['memory'])
                    ]
                    self.assertCountEqual(knows, ('顾言', '林澈'))
                else:
                    absent = next(
                        e
                        for e in branch.data['log']
                        if e.get('posting') == table['source']
                        and e['from'] == '顾言'
                        and e.get('tableAction') == 'attendance_choice'
                    )
                    self.assertFalse(absent['attending'])

    def test_a_host_on_key_duty_can_miss_their_own_table(self):
        g = Campaign(1, map_version=3)
        until(g, 7, 19)
        table = next(t for t in g.data['tables'] if t.get('host') == '陈冬')
        choice = next(
            e
            for e in g.data['log']
            if e.get('posting') == table['source']
            and e['from'] == '陈冬'
            and e.get('tableAction') == 'attendance_choice'
        )
        self.assertFalse(choice['attending'])
        self.assertIn('领钥匙', choice['text'])
        sheet = next(
            e for e in g.data['log'] if e.get('tableAction') == 'sheet' and e['because'] == table['source']
        )
        self.assertTrue(sheet['signers'])
        self.assertNotIn('陈冬', sheet['signers'])
        self.assertFalse(
            any(e.get('tableAction') == 'account' and e.get('sheet') == sheet['id'] for e in g.data['log'])
        )

    def test_confirmed_volunteer_still_keeps_a_municipal_key_with_resident_tables_enabled(self):
        g = Campaign(18)
        for day in range(1, 11):
            g.act({'type': 'order', 'id': 'water' if day < 7 else 'extend'})
            g.act({'type': 'advance', 'target': 'day'})
        pump, canal = g.data['handovers'][-2:]
        self.assertTrue(g.data['outcome']['won'])
        self.assertEqual((pump['owner'], canal['owner'], canal['who']), ('反叛者', '市政', '晚班领班'))
        self.assertTrue(any(t.get('host') for t in g.data['tables']))

    def test_a_later_trial_can_be_asked_about_by_its_table_date(self):
        g = Campaign(9, map_version=3)
        until(g, 8, 14)
        used = next(e for e in g.data['log'] if e.get('tableAction') == 'use_sample' and e['from'] == '顾言')
        for n in ('林澈', '顾言', '童宁'):
            g.act({'type': 'letter', 'to': n, 'text': '昨天晚桌拿的样纸，顾言后来有没有真正试过？你怎么知道？'})
        until(g, 8, 16)
        answers = {e['from']: e for e in g.snapshot()['inbox'] if e.get('replyTo')}
        self.assertEqual(answers['顾言']['because'], used['id'])
        self.assertIn('回信', answers['林澈']['text'])
        self.assertNotIn('轮值簿上的相似人名', answers['童宁']['text'])

    def test_only_the_organizer_knows_the_private_reason_to_open_the_table(self):
        g=Campaign(9,map_version=3)
        until(g,7,19)
        for n in ('林澈','顾言'):
            g.act({'type':'letter','to':n,'text':'林澈为什么办今天的晚桌？'})
        until(g,7,20)
        answers={e['from']:e['text'] for e in g.snapshot()['inbox'] if e.get('replyTo')}
        self.assertIn('补核',answers['林澈'])
        self.assertNotIn('补核',answers['顾言'])
        self.assertIn('邀请',answers['顾言'])
        self.assertNotIn('我打算赴约',answers['顾言'])
