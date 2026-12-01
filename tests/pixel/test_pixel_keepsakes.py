import unittest

from bunker.pixel.campaign import Campaign
from bunker.pixel.perspective import mayor_view


class Keepsakes(unittest.TestCase):
    def test_local_meetings_followed_by_private_or_public_records(self):
        observed = set()
        for seed in range(12):
            g = Campaign(seed, opening='routine', map_version=3)
            end = Campaign.restore(g.dump())
            while not g.data['outcome']:
                g._step()
            while not end.data['outcome']:
                end.act({'type': 'advance', 'target': 'day'})
            self.assertEqual(g.dump(), end.dump())
            public = {r['id'] for r in mayor_view(g.snapshot())['events']}
            for r in g.data['log']:
                action = r.get('keepsakeAction')
                if not action:
                    continue
                observed.add(action)
                if action == 'show':
                    self.assertEqual(r['time'], '13:00')
                    self.assertNotIn(r['id'], public)
                if action == 'offer':
                    self.assertEqual(r['to'], '市长')
                    self.assertIn(r['id'], public)
        self.assertTrue({'show', 'offer', 'keep'} <= observed)

    def test_reader_writes_only_after_matching_local_post_and_object_can_be_seen_again(self):
        outcomes = set()
        for seed in range(12):
            start = Campaign(seed, opening='routine', map_version=3)
            while not start.data['outcome'] and not any(o['id'].startswith('keepsake/') for o in start._orders()):
                start._step()
            if start.data['outcome']:
                continue
            key = next(o['id'].split('/')[1] for o in start._orders() if o['id'].startswith('keepsake/'))
            for decision in ('post', 'file'):
                g = Campaign.restore(start.dump())
                g._order(f'keepsake/{key}/{decision}')
                while not g.data['outcome']:
                    g._step()
                case = g.data['keepsakes'][key]
                events = [e for e in g.data['log'] if e.get('keepsake') == key]
                asks = [e for e in events if e.get('keepsakeAction') == 'ask']
                if decision == 'file':
                    self.assertFalse(asks)
                for ask in asks:
                    self.assertEqual(ask['because'], case['decision'])
                    reader = g.people[ask['from']]
                    self.assertTrue(any(m['source'] == case['decision'] and m['tag'] == 'notice'
                                        for m in reader['memory']))
                outcomes.update(e.get('keepsakeAction') for e in events)
                for visit in (e for e in events if e.get('keepsakeAction') == 'inspect'):
                    self.assertEqual((visit['kind'], visit['from'], visit['to']),
                                     ('talk', case['owner'], asks[0]['from']))
        self.assertTrue({'ask', 'answer', 'introduce', 'inspect'} <= outcomes)

    def test_filing_is_acknowledged_only_by_witness_and_posting_requires_reading(self):
        g = Campaign(5, opening='routine', map_version=3)
        while not g.data['outcome'] and not any(o['id'].startswith('keepsake/') for o in g._orders()):
            g._step()
        option = next(o['id'] for o in g._orders() if o['id'].startswith('keepsake/'))
        key = option.split('/')[1]
        saved = g.dump()
        witness = saved['keepsakes'][key]['witness']
        original_trust = g.people[witness]['trust'].get('市长', 50)
        for decision in ('file', 'post'):
            fork = Campaign.restore(saved)
            fork._order(f'keepsake/{key}/{decision}')
            c = fork.data['keepsakes'][key]
            if decision == 'post':
                self.assertEqual(fork.people[witness]['trust'].get('市长', 50), original_trust)
                board = fork.data['log'][int(c['decision'][1:])-1]['postedAt']
                fork._move(witness, board, '午饭时看板')
                fork._read_board(witness)
            self.assertEqual(fork.people[witness]['trust'].get('市长', 50), original_trust + 5)
            fork._read_board(witness)
            self.assertEqual(fork.people[witness]['trust'].get('市长', 50), original_trust + 5)
            knows = [n for n,p in fork.people.items() if any(m['tag']=='kept_word' and m['source']==c['proof']
                                                             for m in p['memory'])]
            self.assertEqual(knows, [witness])

    def test_mayor_can_ask_about_the_keepsake_without_learning_the_private_family_story(self):
        g = Campaign(5, opening='routine', map_version=3)
        while not any(o['id'].startswith('keepsake/') for o in g._orders()):
            g._step()
        from bunker.pixel.keepsakes import ITEMS
        key = next(k for k,c in g.data['keepsakes'].items() if c['state']=='offered')
        c = g.data['keepsakes'][key]
        outsider = next(n for n in g.people if n not in (c['owner'], c['witness']))
        item, marking, hearsay = ITEMS[key]
        for n in (c['witness'], outsider):
            g.act(dict(type='letter', to=n, text=f'你亲眼见过{item}吗？看到了什么？'))
        g._step()
        mail = g.snapshot()['inbox']
        witness = next(e for e in reversed(mail) if e.get('replyTo') and e['from']==c['witness'])
        unknown = next(e for e in reversed(mail) if e.get('replyTo') and e['from']==outsider)
        self.assertIn(marking, witness['text'])
        self.assertNotIn(hearsay, witness['text'])
        self.assertNotIn(marking, unknown['text'])
        self.assertIn('没有', unknown['text'])

    def test_a_friends_receipt_cannot_be_counted_as_the_mayors_word(self):
        from bunker.pixel import dissent
        g = Campaign(2, opening='routine', map_version=3)
        name = '阿岚'
        g.people[name]['debt'] = 2
        g._move(name, g.people['季师傅']['place'], '拿回个人副本')
        proof = g._talk('季师傅', name, '昨天答应带来的副本在这里。', 'copy_returned')
        g._remember(name, 'kept_word', '季师傅按约带回了副本。', proof['id'])
        g.act(dict(type='letter', to=name, text='我答应你今天补休。'))
        dissent.renew(g, name)
        vote = next(e for e in reversed(g.data['log']) if e.get('civicChoice'))
        self.assertIsNone(vote['prior'])

    def test_physical_handoffs_reach_neighboring_free_tiles(self):
        from bunker.pixel.space import floor_tiles, obstacles
        moved = 0
        for seed in range(8):
            g = Campaign(seed, opening='routine', profiles='varied', map_version=3)
            while not g.data['outcome']:
                for option in g._orders():
                    if option['id'].startswith('keepsake/') and option['id'].endswith('/post'):
                        g._order(option['id'])
                cut = len(g.data['log'])
                g._step()
                for event in g.data['log'][cut:]:
                    if event.get('keepsakeAction') not in ('show', 'inspect'):
                        continue
                    a, b = event['positions']
                    self.assertEqual(a['floor'], b['floor'])
                    self.assertEqual(abs(a['x']-b['x'])+abs(a['y']-b['y']), 1)
                    for name in (event['from'], event['to']):
                        path = g.people[name]['route']
                        moved += int(len(path)>1)
                        occupied = {(p['route'][-1]['x'],p['route'][-1]['y']) for n,p in g.people.items()
                                    if n!=name and p['route'][-1]['floor']==path[0]['floor']}
                        for prev,p in zip(path,path[1:]):
                            self.assertEqual(abs(prev['x']-p['x'])+abs(prev['y']-p['y']), 1)
                            self.assertNotIn((p['x'],p['y']), occupied)
                            self.assertNotEqual(floor_tiles(p['floor'],3)[p['y']][p['x']], '#')
                            self.assertNotIn((p['x'],p['y']), obstacles(p['floor'],3))
        self.assertGreater(moved, 0)

    def test_extra_hour_delivers_due_mail_but_does_not_stop_the_mayor_for_a_private_showing(self):
        g = Campaign(5, opening='routine', map_version=3)
        while not g.data['outcome'] and g._next_node() != (g.day, 13):
            g._step()
        saved = g.dump()
        from bunker.pixel.delegation import when
        g.data['delegations'].append(dict(status='scheduled', due=when(g.day, 12*60+45),
                                         sender='档案值班员', target='晚班领班', words='过午再来看板',
                                         intent=g.data['log'][0]['id'], source=g.data['log'][0]['id']))
        state = g.act(dict(type='advance', target='step'), perspective='observer')
        self.assertEqual(state['time'], '13:00')
        mail = next(e for e in g.data['log'] if e.get('delegation'))
        seen = next(e for e in g.data['log'] if e.get('keepsakeAction')=='show')
        self.assertEqual(mail['time'], '12:45')
        self.assertLess(int(mail['id'][1:]), int(seen['id'][1:]))
        mayor = Campaign.restore(saved)
        self.assertEqual(mayor.act(dict(type='advance', target='step'), perspective='mayor')['time'], '14:00')

    def test_legacy_world_has_no_items_or_extra_hours_invented_on_load(self):
        g = Campaign(5, opening='routine', map_version=3)
        old = g.dump()
        old.pop('keepsakes')
        replay = Campaign.restore(old)
        while not replay.data['outcome']:
            replay._step()
            self.assertNotIn(replay.hour, (13,15))
        self.assertFalse(any('keepsakeAction' in e for e in replay.data['log']))

    def test_attributed_notice_requires_named_reader_local_authority_and_clear_conflict(self):
        from bunker.pixel.campaign import BOARDS
        from bunker.pixel.keepsakes import ITEMS
        from bunker.simulation.world import ROSTER
        g = Campaign(4, opening='routine', profiles='varied', map_version=3)
        while not any(o['id'].startswith('keepsake/') for o in g._orders()):
            g._step()
        key, c = next((k,v) for k,v in g.data['keepsakes'].items() if v['state']=='offered')
        name = c['witness']
        paper = ITEMS[key][0]
        saved = g.dump()
        board = BOARDS[ROSTER[name]['部门']]
        wrong = f'{name}同意公开{paper}的物主姓名和家里传闻。'
        for claim, conflict in [(wrong, True), (f'{name}只同意公开{paper}的实物特征。', False),
                                ('听说'+wrong, False), (wrong[:-1]+'吗？', False),
                                (f'{name}同意公开{paper}的特征，不公开持有人姓名。',False)]:
            fork = Campaign.restore(saved)
            posted = fork.act(dict(type='notice', postedAt=board, text=claim))['board'][-1]
            fork.act(dict(type='advance', target='day'))
            disputes = [e for e in fork.data['log'] if e.get('keepsakeAction','').startswith('correct_')
                        and e.get('because') == posted['id']]
            self.assertEqual(len(disputes), int(conflict))
            if disputes:
                claim_response = disputes[0]
                self.assertEqual(claim_response['from'], name)
                self.assertEqual(claim_response['authoritySource'], c['offered'])
                self.assertNotIn(c['owner'], claim_response['text'])
                self.assertIn(posted['id'], fork.people[name]['heard'])

    def test_a_witness_who_kept_the_item_private_never_authorized_their_signature(self):
        from bunker.pixel.campaign import BOARDS
        from bunker.pixel.keepsakes import ITEMS
        from bunker.simulation.world import ROSTER
        g = Campaign(2, opening='routine', map_version=3)
        while not any(c['state']=='kept' for c in g.data['keepsakes'].values()):
            g._step()
        key, c = next((k,c) for k,c in g.data['keepsakes'].items() if c['state']=='kept')
        who = c['witness']
        board = BOARDS[ROSTER[who]['部门']]
        notice = g.act(dict(type='notice', text=f'{who}同意公开{ITEMS[key][0]}的实物特征。', postedAt=board))['board'][-1]
        g._move(who, board, '亲自核对署名')
        g._read_board(who)
        dispute = next(e for e in g.data['log'] if e.get('because')==notice['id'] and e.get('keepsakeAction','').startswith('correct_'))
        actual = g.data['log'][int(dispute['authoritySource'][1:])-1]
        self.assertEqual(actual['keepsakeAction'], 'keep')
        self.assertIn('没有递交', dispute['text'])
