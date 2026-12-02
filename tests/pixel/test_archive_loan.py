import tempfile
import unittest
from pathlib import Path

from bunker.pixel.server import Session


class ArchiveLoanTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.session = Session(Path(self.temp.name) / "save.json", offline=True)

    def start(self, seed=18):
        self.assertIn("archive", self.session.state().get("sceneOpenings", []))
        return self.session.action(dict(type="new", mode="campaign", opening="archive", seed=seed))

    def test_sealed_history_and_physical_receipt(self):
        state = self.start()
        self.assertEqual(state["perspective"], "mayor")
        self.session.action(dict(type="order", id="archive/hold"))
        state = self.session.action(dict(type="advance", target="shift"))
        records = self.session.secret_history(state["revision"])
        self.assertTrue(any(e.get("archiveAct") == "inventory" for e in state["inbox"]))
        self.assertTrue(any(not e["mayorSaw"] for e in records))
        hidden = {e["id"] for e in records if not e["mayorSaw"]}
        self.assertFalse(hidden.intersection(e["id"] for e in state["events"]))
        self.assertEqual(state, self.session.state())

    def test_rewind_yesterdays_decision_with_same_seed(self):
        self.start()
        cmd = dict(type="order", id="archive/permit")
        self.session.action(dict(type="advance", target="quarter"))
        before = self.session.world.dump()
        self.session.action(cmd)
        tomorrow = self.session.action(dict(type="advance", target="day"))
        key = tomorrow["rewindDecisions"][0]["id"]
        self.session.action(dict(type="rewind", decision=key))
        self.assertEqual(self.session.world.dump(), before)
        self.session.action(cmd)
        again = self.session.action(dict(type="advance", target="day"))
        self.assertEqual(tomorrow["events"], again["events"])

    def test_hold_can_be_obeyed_or_broken_and_a_request_can_be_declined(self):
        from bunker.pixel.campaign import Campaign
        outcomes = set()
        for seed in range(32):
            g = Campaign(seed, opening='archive', profiles='varied', map_version=3)
            g.act(dict(type='order', id='archive/hold'))
            g.act(dict(type='advance', target='shift'))
            actions = {e.get('archiveAct') for e in g.data['log']}
            outcomes.update(actions)
            if 'pickup' in actions:
                self.assertIn('accepted', actions)
            if 'declined' in actions:
                self.assertNotIn('pickup', actions)
        self.assertTrue({'pickup','declined','request','invite'} <= outcomes, outcomes)

    def test_private_permission_after_resident_asks_works_from_order_menu(self):
        from bunker.pixel.campaign import Campaign
        for seed in range(40):
            g = Campaign(seed, opening='archive', profiles='varied', map_version=3)
            g.act(dict(type='order',id='archive/hold'))
            while g.minute < 720:
                g._step()
            case = g.data['archiveLoan']
            if case['stage'] == 'ask':
                break
        self.assertEqual(case['stage'], 'ask')
        g.act(dict(type='order',id='archive/permit'))
        g.act(dict(type='advance',target='shift'))
        self.assertTrue(any(e.get('archiveAct') == 'errand' for e in g.data['log']))

    def test_public_clarification_is_known_only_after_reading_and_can_change_answer(self):
        from bunker.pixel.campaign import Campaign
        from bunker.pixel.archive_loan import ARCHIVE, reply
        g = Campaign(7,opening='archive',profiles='varied',map_version=3)
        g.act(dict(type='notice', text='请大家留意，照片原件不能带离档案室。', postedAt='下层换班板'))
        notice = g.data['log'][-1]
        peer = g.data['archiveLoan']['peer'] if 'peer' in g.data['archiveLoan'] else '唐梅'
        def ask(name):
            q = g._letter('市长',name,'你知道我关于合影的通告写了什么吗？')
            return reply(g,name,dict(text=q['text'], source=q['id']),[])[0]
        g._move(peer,'中层换班板','看贴纸')
        g._read_board(peer)
        self.assertNotIn('不能带离',ask(peer))
        g._move(peer,'下层换班板','看贴纸')
        g._read_board(peer)
        self.assertIn(notice['text'],ask(peer))

    def test_case_can_end_with_a_witness_initiating_a_followup_on_day_two(self):
        from bunker.pixel.campaign import Campaign
        outcomes = set()
        for seed in range(15):
            g = Campaign(seed, opening='archive', profiles='varied', map_version=3)
            g.act(dict(type='order',id='archive/permit'))
            g.act(dict(type='advance',target='shift'))
            g.act(dict(type='advance',target='shift'))
            seen = [e for e in g.data['log'] if e.get('archiveAct') == 'view']
            for e in g.data['log']:
                if e.get('archiveAct') == 'followup':
                    self.assertEqual(e['day'],2)
                    self.assertIn(e['because'],[s['id'] for s in seen])
                    outcomes.add(e['to'])
        self.assertIn('市长',outcomes)
        self.assertGreater(len(outcomes),1)

    def test_model_choices_use_only_mail_the_resident_received_and_keep_a_physical_boundary(self):
        import json
        from bunker.pixel.campaign import Campaign
        g = Campaign(7, opening='archive', profiles='varied', map_version=3)
        calls = []
        def choose(messages, seed):
            packet = json.loads(messages[-1]['content'])
            calls.append(packet)
            options = packet['可选行动']
            return next((o for o in options if '托人带原件' in o or '婉拒' in o), options[0])
        g.decider = choose
        g.act(dict(type='order',id='archive/hold'))
        g.act(dict(type='advance',target='shift'))
        actors = [p for p in calls if '合影' in p.get('正在处理','')]
        self.assertEqual(len(actors),2)
        self.assertIn('先问我',str(actors[0]['我收到的消息']))
        self.assertNotIn('先问我',str(actors[1]['我收到的消息']))
        self.assertTrue(any(e.get('archiveAct')=='declined' for e in g.data['log']))
        self.assertFalse(any(e.get('archiveAct')=='pickup' for e in g.data['log']))

    def test_keeper_answers_current_custody_from_latest_inventory_not_stale_pickup(self):
        from bunker.pixel.campaign import Campaign
        g = Campaign(7, opening='archive', profiles='varied', map_version=3)
        g.act(dict(type='order',id='archive/hold'))
        g.act(dict(type='advance',target='shift'))
        g.act(dict(type='letter',to='档案值班员',text='现在照片原件在哪里？'))
        while g.data['pending']:
            g._step()
        self.assertIn('在档案柜里',g.snapshot()['inbox'][-1]['text'])

    def test_no_bystander_can_infer_private_instructions_from_a_leading_question(self):
        from bunker.pixel.campaign import Campaign
        g = Campaign(7, opening='archive', profiles='varied', map_version=3)
        g.act(dict(type='order',id='archive/hold'))
        g.act(dict(type='advance',target='shift'))
        g.act(dict(type='letter',to='唐梅',text='你当时知道市长不准把照片带下楼吗？'))
        while g.data['pending']:
            g._step()
        answer=g.snapshot()['inbox'][-1]['text']
        self.assertIn('没有收到',answer)
        self.assertNotIn('我知道',answer)

    def test_model_recommendation_does_not_erase_all_personal_and_policy_differences(self):
        import json
        from bunker.pixel.campaign import Campaign
        pairs = []
        for seed in range(12):
            actions = []
            for policy in ('hold','permit','invite'):
                g = Campaign(seed, opening='archive', profiles='varied', map_version=3)
                def always_wait(messages, _):
                    o = json.loads(messages[-1]['content'])['可选行动']
                    return next((x for x in o if x.startswith('先留柜')),o[0])
                g.decider = always_wait
                g.act(dict(type='order',id='archive/' + policy))
                while g.minute < 720:
                    g._step()
                actions.append(g.data['archiveLoan']['stage'])
            pairs.append(actions)
        self.assertTrue(any(len(set(row))>1 for row in pairs))
        self.assertTrue(any('wait' in row for row in pairs))

    def test_formal_mayor_has_time_to_answer_before_any_private_decision(self):
        from bunker.pixel.campaign import Campaign
        opportunities = []
        for seed in range(12):
            g = Campaign(seed, opening='formal', map_version=3, profiles='varied')
            while g.day <= 5 and not g.data['outcome'] and 'archiveLoan' not in g.data:
                g._step()
            if 'archiveLoan' in g.data:
                self.assertGreater(g.day,1)
                opportunities.append(g.time)
                self.assertEqual(g.data['archiveLoan']['stage'],'filed')
                self.assertTrue(any(o['id']=='archive/hold' for o in g._orders()))
                break
        self.assertTrue(opportunities)

    def test_questions_quoting_instructions_and_conditional_ideas_do_not_change_policy(self):
        from bunker.pixel.campaign import Campaign
        g = Campaign(7, opening='archive', profiles='varied',map_version=3)
        for msg in ('如果允许把照片带去食堂，你打算找谁', '有人说“把原件带去食堂”，这句话你听见过吗', '不是让你带去食堂，我只是想问照片的来历。'):
            g.act(dict(type='letter',to='档案值班员',text=msg))
            while g.data['pending']:
                g._step()
            self.assertEqual(g.data['archiveLoan']['policy'],'undecided',msg)

    def test_everyone_who_borrows_clause_is_not_misread_as_question(self):
        from bunker.pixel.campaign import Campaign
        g = Campaign(7, opening='archive', profiles='varied',map_version=3)
        g.act(dict(type='letter',to='档案值班员',text='原件留在档案室，谁来借都先问我。'))
        while g.data['pending']:
            g._step()
        self.assertEqual(g.data['archiveLoan']['policy'],'hold')

    def test_acceptance_is_distinct_from_borrowing_and_cannot_claim_knowledge_of_mayor_order(self):
        from bunker.pixel.campaign import Campaign
        g = Campaign(7, opening='archive', profiles='varied',map_version=3)
        g.act(dict(type='order',id='archive/hold'))
        while g.minute < 12*60+15:
            g._step()
        e = next(e for e in g.data['log'] if e.get('archiveAct')=='accepted')
        g.act(dict(type='letter',to=e['from'],text='你已经把照片带走了吗？'))
        while g.data['pending']:
            g._step()
        self.assertIn('还没取', g.snapshot()['inbox'][-1]['text'])
        self.assertIsNone(g.data['archiveLoan']['holder'])

    def test_pickup_and_view_need_a_walk_and_neighbors_in_the_same_room(self):
        from bunker.pixel.campaign import Campaign
        g = Campaign(7, opening='archive', profiles='varied',map_version=3)
        g.act(dict(type='order',id='archive/hold'))
        g.act(dict(type='advance',target='shift'))
        steps = [e for e in g.data['log'] if e.get('archiveAct') == 'depart']
        pickup = next(e for e in g.data['log'] if e.get('archiveAct')=='pickup')
        view = next(e for e in g.data['log'] if e.get('archiveAct')=='view')
        for e in (pickup,view):
            self.assertTrue(any(d['from'] in (e['from'],e['to']) and d['time'] < e['time'] for d in steps))
            a,b = e['positions']
            self.assertEqual(a['floor'],b['floor'])
            self.assertEqual(abs(a['x']-b['x'])+abs(a['y']-b['y']),1)
        self.assertNotEqual(view['time'],'14:00')  # 唐梅 is still taking the scheduled water reading then.

    def test_recognizer_can_go_to_canteen_even_if_custodian_silently_keeps_photo(self):
        from bunker.pixel.campaign import Campaign
        g = Campaign(7,opening='archive',profiles='varied',map_version=3)
        # The keeper decides to wait. No letter reaches the reader about this.
        g.data['archiveLoan']['stage'] = 'wait'
        up_to = 15 * 60
        while g.minute < up_to:
            g._step()
        reader = g.data['archiveLoan']['reader']
        self.assertTrue(any(e.get('archiveAct')=='arrive' and e['from']==reader and
                            e.get('place')=='中层食堂' for e in g.data['log']))
        self.assertFalse(any(e.get('archiveAct')=='view' for e in g.data['log']))

    def test_opened_secret_log_can_show_exact_sources_at_decision_time(self):
        state = self.start(7)
        self.session.action(dict(type='order', id='archive/hold'))
        state = self.session.action(dict(type='advance', target='shift'))
        rows = self.session.secret_history(state['revision'])
        decision = next(e for e in rows if e['archiveAct']=='choice')
        self.assertTrue(any('先问我' in e['原话'] for e in decision.get('decisionMail', [])))
        self.assertNotIn('decisionMail',state)

    def test_private_board_read_does_not_expose_who_read_through_the_order_menu(self):
        from bunker.pixel.campaign import Campaign
        g = Campaign(7,opening='archive',profiles='varied',map_version=3)
        g.act(dict(type='notice',text='照片原件不能带离档案室。',postedAt='上层换班板'))
        g._move('档案值班员','上层换班板','路过')
        before = g._orders()
        g._read_board('档案值班员')
        self.assertEqual(g.data['archiveLoan']['policy'],'hold')
        self.assertEqual(before,g._orders())

    def test_save_preserves_mayoral_seat_and_yesterdays_marks_across_a_different_world(self):
        self.start(7)
        before = self.session.world.dump()
        self.session.action(dict(type='order',id='archive/hold'))
        self.session.action(dict(type='save'))
        self.session.action(dict(type='perspective',value='observer'))
        self.session.action(dict(type='new',mode='campaign',seed=384,opening='routine'))
        loaded = self.session.action(dict(type='load'))
        self.assertEqual(loaded['perspective'],'mayor')
        key = loaded['rewindDecisions'][0]['id']
        self.session.action(dict(type='rewind',decision=key))
        self.assertEqual(self.session.world.dump(),before)

    def test_witness_can_answer_a_false_public_account_using_only_firsthand_evidence(self):
        from bunker.pixel.campaign import Campaign
        def read_as(name):
            g = Campaign(7,opening='archive',profiles='varied',map_version=3)
            g.act(dict(type='order',id='archive/hold'))
            g.act(dict(type='advance',target='shift'))
            g.act(dict(type='notice',text='澄清：合影原件从未离开档案室。',postedAt='下层换班板'))
            g.people[name]['trust']['市长']=85
            g._move(name,'下层换班板','来读澄清')
            g._read_board(name)
            g._read_board(name)
            return [e for e in g.data['log'] if e.get('archiveAct')=='correction' and e['from']==name]
        corrections=read_as('卢青')
        self.assertEqual(len(corrections),1)
        self.assertIn('食堂',corrections[0]['text'])
        self.assertEqual(read_as('雪莉'),[])

    def test_scene_step_stops_on_public_windows_and_the_mayors_own_mail(self):
        state = self.start(52)
        first = self.session.action(dict(type='advance',target='step'))
        self.assertEqual(first['time'],'11:45')
        self.session.action(dict(type='letter',to='档案值班员',text='照片在哪里？'))
        reply = self.session.action(dict(type='advance',target='step'))
        self.assertTrue(any(e.get('archiveAct')=='answer' and e['time']==reply['time'] for e in reply['inbox']))
        self.session.action(dict(type='order',id='archive/invite'))
        next_stop = self.session.action(dict(type='advance',target='step'))
        self.assertEqual(next_stop['time'],'15:45')

    def test_closed_book_does_not_reveal_private_reader_of_the_photo_notice(self):
        self.start()
        self.session.action(dict(type='notice',text='照片原件留在档案室。',postedAt='上层换班板'))
        g=self.session.world
        g._move('孟兰','上层换班板','来读通告')
        g._read_board('孟兰')
        self.assertFalse(any(e['from']=='孟兰' and '读到' in e['text'] and '照片原件' in e['text']
                             for e in self.session.state()['events']))

    def test_custodian_cannot_count_a_cabinet_from_another_floor(self):
        from bunker.pixel.campaign import Campaign
        from bunker.pixel.archive_loan import tick
        g = Campaign(52,opening='archive',profiles='varied',map_version=3)
        g.data.update(hour=18)
        g.data['archiveLoan']['stage']='wait'
        g._move('档案值班员','中层食堂','被临时调离')
        tick(g)
        report = next(e for e in g.data['log'] if e.get('archiveAct')=='inventory')
        self.assertNotIn('在档案柜里',report['text'])
        self.assertIn('没能',report['text'])

    def test_changed_instruction_can_cancel_a_promised_trip_before_pickup(self):
        from bunker.pixel.campaign import Campaign
        g = Campaign(7,opening='archive',profiles='varied',map_version=3)
        g.act(dict(type='order',id='archive/permit'))
        while g.minute < 12*60+15:
            g._step()
        c=g.data['archiveLoan']
        self.assertEqual(c['stage'],'collect')
        g.people[c['keeper']]['trust']['市长']=95
        g.people[c['keeper']]['concern']=10
        g.act(dict(type='order',id='archive/hold'))
        g.act(dict(type='advance',target='shift'))
        self.assertTrue(any(e.get('archiveAct')=='cancel_errand' and e['to']==c['peer'] for e in g.data['log']))
        self.assertFalse(any(e.get('archiveAct')=='pickup' for e in g.data['log']))

    def test_a_negated_delivery_never_turns_into_permission_or_a_recall(self):
        from bunker.pixel.campaign import Campaign
        g = Campaign(52,opening='archive',profiles='varied',map_version=3)
        g.act(dict(type='letter',to='档案值班员',text='别把照片带去食堂。'))
        while g.data['pending']: g._step()
        self.assertEqual(g.data['archiveLoan']['policy'],'hold')
        g.act(dict(type='order',id='archive/permit'))
        while g.minute < 14*60: g._step()
        holder=g.data['archiveLoan']['holder']
        self.assertTrue(holder)
        g.act(dict(type='letter',to=holder,text='请不要把照片原件送回档案室，我还在问物主。'))
        while g.data['pending']: g._step()
        self.assertNotIn(holder,g.data['archiveLoan']['returnRequests'])

    def test_family_owner_explains_their_own_request_without_consent_to_publication(self):
        from bunker.pixel.campaign import Campaign
        g=Campaign(52,opening='archive',profiles='varied',map_version=3)
        owner=g.data['archiveLoan']['owner']
        g.act(dict(type='letter',to=owner,text='你原先同意公开张贴这张照片了吗？'))
        while g.data['pending']: g._step()
        response=g.snapshot()['inbox'][-1]
        self.assertIn('辨认',response['text'])
        self.assertIn('公开',response['text'])
        self.assertEqual(response['because'],g.data['archiveLoan']['source'])

    def test_same_save_private_warning_to_courier_can_change_acceptance_without_telling_keeper(self):
        from bunker.pixel.campaign import Campaign
        start=Campaign(52,opening='archive',profiles='varied',map_version=3)
        start.act(dict(type='order',id='archive/permit'))
        courier=start.data['archiveLoan']['owner']
        before=start.dump()
        def finish(warn):
            g=Campaign.restore(before)
            if warn:
                g.act(dict(type='letter',to=courier,text='请你不要把照片原件带出档案室。'))
            g.act(dict(type='advance',target='shift'))
            return g
        plain,cautious=finish(False),finish(True)
        self.assertTrue(any(e.get('archiveAct')=='pickup' for e in plain.data['log']))
        self.assertFalse(any(e.get('archiveAct')=='pickup' for e in cautious.data['log']))
        self.assertEqual(cautious.data['archiveLoan']['policy'],'permit')
        no=next(e for e in cautious.data['log'] if e.get('archiveAct')=='declined')
        self.assertIn('私信',no['text'])

    def test_courier_can_retract_an_acceptance_after_personal_warning_before_pickup(self):
        from bunker.pixel.campaign import Campaign
        g=Campaign(52,opening='archive',profiles='varied',map_version=3)
        g.act(dict(type='order',id='archive/permit'))
        while g.minute < 12*60+15: g._step()
        c=g.data['archiveLoan']
        self.assertEqual(c['stage'],'collect')
        courier=c['peer']
        g.people[courier]['trust']['市长']=90
        g.act(dict(type='letter',to=courier,text='别把照片原件带出档案室。'))
        g.act(dict(type='advance',target='shift'))
        self.assertTrue(any(e.get('archiveAct')=='retract' and e['from']==courier for e in g.data['log']))
        self.assertIsNone(c['holder'])
        self.assertFalse(any(e.get('archiveAct')=='pickup' for e in g.data['log']))

    def test_recipient_with_a_competing_promised_shift_can_report_a_late_return(self):
        from bunker.pixel.campaign import Campaign
        g=Campaign(7,opening='archive',profiles='varied',map_version=3)
        g.act(dict(type='order',id='archive/hold'))
        while g.minute < 15*60+45: g._step()
        c=g.data['archiveLoan']
        courier=c['holder']
        before=g.dump()
        def run(tired):
            world=Campaign.restore(before)
            if tired:
                worker=world.people[courier]
                worker.update(energy=34,debt=2)
            world.act(dict(type='advance',target='shift'))
            return world
        quick,late=run(False),run(True)
        self.assertIsNone(quick.data['archiveLoan']['holder'])
        self.assertEqual(late.data['archiveLoan']['holder'],courier)
        self.assertTrue(any(e.get('archiveAct')=='delayed' and e['from']==courier for e in late.data['log']))
        late.act(dict(type='advance',target='shift'))
        self.assertIsNone(late.data['archiveLoan']['holder'])

    def test_indirect_recall_replies_to_the_sender_and_the_mayor_receives_attributed_news(self):
        from bunker.pixel.campaign import Campaign
        g=Campaign(52,opening='archive',profiles='varied',map_version=3)
        g.act(dict(type='order',id='archive/hold'))
        while g.minute < 14*60: g._step()
        case=g.data['archiveLoan']
        holder=case['holder']
        g.act(dict(type='letter',to=case['keeper'],text='请把照片原件送回档案室，送到后告诉我。'))
        g.act(dict(type='advance',target='shift'))
        done=next(e for e in g.data['log'] if e.get('archiveAct')=='returned')
        self.assertEqual((done['from'],done['to']),(holder,case['keeper']))
        forwarded=next(e for e in g.data['log'] if e.get('archiveAct')=='return_news')
        self.assertEqual((forwarded['from'],forwarded['to']),(case['keeper'],'市长'))
        self.assertEqual(forwarded['because'],done['id'])

    def test_two_day_scene_offers_only_deadlines_inside_its_playable_horizon(self):
        state=self.start()
        self.assertEqual(state['termDays'],2)
        self.session.action(dict(type='advance',target='day'))
        later=self.session.state()
        self.assertTrue(all(o['due'] < 2 * 1440 for o in later['mailDeadlines']))

    def test_rewinding_mail_keeps_the_previous_same_day_order_checkpoint(self):
        self.start()
        self.session.action(dict(type='order',id='archive/hold'))
        earlier=self.session.crossroad
        self.session.action(dict(type='advance',target='quarter'))
        state=self.session.action(dict(type='letter',to='雪莉',text='你看过合影吗？'))
        self.session.action(dict(type='rewind',decision=state['rewindDecisions'][0]['id']))
        self.assertEqual(self.session.crossroad,earlier)

    def test_overdue_original_can_come_back_after_the_second_inventory_in_a_full_term(self):
        from bunker.pixel import archive_loan
        from bunker.pixel.campaign import Campaign

        world = Campaign(52, opening='formal', profiles='varied', map_version=3)
        archive_loan.open_case(world)
        world.act(dict(type='order', id='archive/permit'))
        while world.minute < 14 * 60:
            world._step()
        case = world.data['archiveLoan']
        courier = case['holder']
        self.assertIsNotNone(courier)
        # The courier is unavailable for two handoffs. The simulation continues on day three.
        world.people[courier]['energy'] = 12
        for day in (1, 2):
            world.data.update(day=day, hour=18, minuteOfHour=0)
            archive_loan.tick(world)
        self.assertEqual(case['holder'], courier)
        self.assertIsNone(world.data['outcome'])
        world.data.update(day=3, hour=9)
        world.people[courier].update(energy=90, shift='')
        world._move(courier, archive_loan.ARCHIVE, '到收件柜')
        archive_loan.tick(world)
        archive_loan.tick(world)
        self.assertIsNone(case['holder'])
        returns = [e for e in world.data['log'] if e.get('archiveAct') == 'return']
        self.assertEqual([(e['day'], e['from']) for e in returns], [(3, courier)])
        world.data['hour'] = 18
        archive_loan.tick(world)
        world.data['day'] = 4
        archive_loan.tick(world)
        inventory_days = [e['day'] for e in world.data['log'] if e.get('archiveAct') == 'inventory']
        self.assertEqual(inventory_days, [1, 2, 3])

    def test_a_relayed_warning_can_change_a_couriers_choice_only_after_the_mail_arrives(self):
        from bunker.pixel.campaign import Campaign

        world = Campaign(52, opening='archive', profiles='varied', map_version=3)
        world.act(dict(type='order', id='archive/permit'))
        before = world.dump()

        def run(message):
            g = Campaign.restore(before)
            if message:
                g.act(dict(type='letter', to='雪莉', text=message))
            g.act(dict(type='advance', target='shift'))
            return g

        plain = run('')
        early = run('请转告林禾：“别把照片原件带出档案室。”')
        late = run('请明天转告林禾：“别把照片原件带出档案室。”')
        picked_up = lambda g: any(e.get('archiveAct') == 'pickup' for e in g.data['log'])
        self.assertTrue(picked_up(plain))
        self.assertTrue(picked_up(late))
        self.assertFalse(picked_up(early))
        self.assertEqual(early.data['archiveLoan']['policy'], 'permit')
        warning = next(e for e in early.data['log'] if e.get('archiveAct') == 'relay')
        self.assertEqual((warning['from'], warning['to']), ('雪莉', '林禾'))
        self.assertNotIn(warning['id'], [e['id'] for e in early.snapshot()['inbox']])
        early.act(dict(type='letter', to='林禾', text='当时你是怎么知道照片原件不准外借的？'))
        while early.data['pending']:
            early._step()
        answer = early.snapshot()['inbox'][-1]
        self.assertIn('雪莉', answer['text'])
        self.assertEqual(answer['because'], warning['id'])

    def test_photo_messenger_cannot_impose_a_quoted_or_hypothetical_order(self):
        from bunker.pixel.campaign import Campaign

        world = Campaign(52, opening='archive', profiles='varied', map_version=3)
        world.act(dict(type='order', id='archive/permit'))
        world.act(dict(type='letter', to='雪莉', text='请转告林禾：“如果照片不能外借，你会去食堂吗？”'))
        world.act(dict(type='advance', target='shift'))
        self.assertNotIn('林禾', world.data['archiveLoan'].get('localPolicies', {}))
        self.assertTrue(any(e.get('archiveAct') == 'pickup' for e in world.data['log']))

    def test_asking_who_sent_the_courier_gets_the_request_even_after_the_return(self):
        from bunker.pixel.campaign import Campaign

        g = Campaign(52, opening='archive', profiles='varied', map_version=3)
        g.act(dict(type='order', id='archive/hold'))
        g.act(dict(type='advance', target='shift'))
        g.act(dict(type='letter', to='林禾', text='是谁让你送这张照片的？他当时怎么说？'))
        while g.data['pending']:
            g._step()
        answer = g.snapshot()['inbox'][-1]
        self.assertIn('档案值班员', answer['text'])
        self.assertIn('食堂', answer['text'])
        self.assertEqual(answer['because'], g.data['archiveLoan']['request'])

    def test_recognizing_a_face_and_knowing_the_year_are_different_questions(self):
        from bunker.pixel.campaign import Campaign

        g = Campaign(52, opening='archive', profiles='varied', map_version=3)
        g.act(dict(type='order', id='archive/hold'))
        g.act(dict(type='advance', target='shift'))
        for name, firsthand in [('林禾', True), ('卢青', True), ('雪莉', False)]:
            g.act(dict(type='letter', to=name, text='你亲眼看过这张照片吗？上面的人和拍摄年份能认出来吗？'))
            while g.data['pending']:
                g._step()
            answer = g.snapshot()['inbox'][-1]
            if firsthand:
                witness = next(e for e in g.data['log'] if e['id'] == answer['because'])
                self.assertEqual(witness.get('archiveAct'), 'view')
                self.assertIn('年份', answer['text'])
            else:
                self.assertIn('没', answer['text'])
                self.assertNotIn('旧邻居', answer['text'])

    def test_free_mail_respects_negation_the_physical_object_and_polite_invitations(self):
        from bunker.pixel.archive_mail import policy_in
        examples = {
            'hold': ('照片不可以外借。', '我不同意任何人把原件带去食堂。', '没有我点头不许拿出档案室。',
                     '把原件锁好，只准在档案室查看。', '照片先收好，谁也别拿出去。'),
            'invite': ('你能请卢青到上层档案室看一眼吗？', '原件留在柜里，请卢青上楼看。'),
            'permit': ('我批准你把这张原件借出去给大家看看。',),
            None: ('林禾说你准许了。', '我没说过允许把照片带出去。', '我暂时不准许公开照片。',
                   '把档案室的椅子带去食堂，照片我明天再问。', '请不要让卢青上楼看照片。'),
        }
        for policy, remarks in examples.items():
            for remark in remarks:
                with self.subTest(remark=remark):
                    self.assertEqual(policy_in(remark), policy)

    def test_question_about_an_order_names_its_actual_source_even_if_someone_else_requested_pickup(self):
        from bunker.pixel.campaign import Campaign
        for route in ('direct', 'relay', 'neither'):
            with self.subTest(route=route):
                g = Campaign(52, opening='archive', profiles='varied', map_version=3)
                g.act(dict(type='order', id='archive/permit'))
                if route != 'neither':
                    message = '照片原件不允许外借。'
                    to = '林禾' if route == 'direct' else '雪莉'
                    words = message if route == 'direct' else f'请转告林禾：“{message}”'
                    g.act(dict(type='letter', to=to, text=words))
                g.act(dict(type='advance', target='shift'))
                g.act(dict(type='letter', to='林禾', text='取照片时，你知道原件不准外借吗？是谁转告你的？'))
                while g.data['pending']:
                    g._step()
                answer = g.snapshot()['inbox'][-1]
                expected = {'direct':'市长的原话', 'relay':'雪莉', 'neither':'没有收到'}
                self.assertIn(expected[route], answer['text'])

    def test_courier_can_ask_the_keeper_for_the_actual_exception_before_collecting(self):
        import json
        from bunker.pixel.campaign import Campaign

        def consult(messages, seed):
            options = json.loads(messages[-1]['content'])['可选行动']
            for wanted in ('托人带原件', '向保管人核对', '答应去取'):
                match = next((o for o in options if wanted in o), None)
                if match:
                    return match
            return options[0]

        g = Campaign(52, opening='archive', profiles='varied', map_version=3, decider=consult)
        g.act(dict(type='order', id='archive/permit'))
        g.act(dict(type='letter', to='林禾', text='照片原件先别带出去。'))
        g.act(dict(type='advance', target='shift'))
        rows = g.data['log']
        check = next(e for e in rows if e.get('archiveAct') == 'verify')
        proof = next(e for e in rows if e.get('archiveAct') == 'verification')
        taken = next(e for e in rows if e.get('archiveAct') == 'pickup')
        self.assertEqual((check['from'], check['to']), ('林禾', '档案值班员'))
        self.assertEqual((proof['from'], proof['to']), (check['to'], check['from']))
        self.assertEqual(proof['replyTo'], check['id'])
        self.assertIn('允许', proof['text'])
        self.assertLess(proof['time'], taken['time'])
        self.assertNotIn(proof['id'], [e['id'] for e in g.snapshot()['inbox']])
        self.assertEqual(sum(e.get('archiveAct') == 'verify' for e in rows), 1)

    def test_courier_waiting_for_the_mayor_can_be_answered_privately_or_left_waiting(self):
        import json
        from bunker.pixel.campaign import Campaign

        def consult(messages, seed):
            options = json.loads(messages[-1]['content'])['可选行动']
            for wanted in ('托人带原件', '给市长写信核对', '答应去取'):
                match = next((o for o in options if wanted in o), None)
                if match:
                    return match
            return options[0]

        g = Campaign(52, opening='archive', profiles='varied', map_version=3, decider=consult)
        g.act(dict(type='order', id='archive/permit'))
        g.act(dict(type='letter', to='林禾', text='请你不要把照片带出档案室。'))
        while g.minute < 12 * 60 + 15:
            g._step()
        question = next(e for e in g.snapshot()['inbox'] if e.get('archiveAct') == 'verify')
        self.assertEqual(question['from'], '林禾')
        inspect = Campaign.restore(g.dump())
        inspect.act(dict(type='letter', to='林禾', text='你收到哪两封互相矛盾的信了？', replyTo=question['id']))
        while inspect.data['pending']:
            inspect._step()
        explanation = inspect.snapshot()['inbox'][-1]
        self.assertIn('档案值班员', explanation['text'])
        self.assertIn('不要把照片带出', explanation['text'])
        self.assertIn('取合影', explanation['text'])
        self.assertEqual(inspect.data['archiveLoan']['stage'], 'checking')
        checkpoint = g.dump()
        for respond in (False, True):
            with self.subTest(respond=respond):
                branch = Campaign.restore(checkpoint)
                branch.decider = consult
                if respond:
                    branch.act(dict(type='letter', to='林禾', text='可以。', replyTo=question['id']))
                branch.act(dict(type='advance', target='shift'))
                pickups = [e for e in branch.data['log'] if e.get('archiveAct') == 'pickup']
                self.assertEqual(bool(pickups), respond)
                self.assertEqual(sum(e.get('archiveAct') == 'verify' for e in branch.data['log']), 1)

    def test_secret_audit_distinguishes_a_rule_a_valid_model_choice_and_an_invalid_or_failed_model(self):
        from bunker.pixel.archive_loan import choose
        from bunker.pixel.campaign import Campaign
        import json
        g = Campaign(52, opening='archive', map_version=3)
        options = {'ask':'去问保管人', 'wait':'先在工作台等'}
        def failing(messages, seed):
            raise RuntimeError('临时断线')
        for model, route in ((None, '离线规则'), (lambda m,s: '给他们都写信算了', '模型选择无效'),
                             (failing, '模型未能应答'), (lambda m,s: '去问保管人', '模型选定')):
            g.decider = model
            action = choose(g, '林禾', '处理核对', options, 'wait')
            event = g.data['log'][-1]
            self.assertEqual(event['choiceRoute'], route)
            self.assertEqual(event['text'],options[action])
        self.session.world = g
        self.session.perspective = 'mayor'
        audited = [e for e in self.session.secret_history(self.session.rev) if e.get('choiceRoute')]
        self.assertEqual(len(audited),4)
        self.assertIn('给他们都写信算了',json.dumps(audited[1],ensure_ascii=False))
        self.assertNotIn('给他们都写信算了',json.dumps(self.session.state(),ensure_ascii=False))

    def test_a_returned_confirmation_can_outweigh_hearsay_but_not_replace_a_personal_order(self):
        import json
        from bunker.pixel.campaign import Campaign

        def verify_first(messages, seed):
            options = json.loads(messages[-1]['content'])['可选行动']
            return next((o for o in options if '向保管人核对' in o or '托人带原件' in o), options[0])

        for via in ('relay', 'personal'):
            with self.subTest(via=via):
                g = Campaign(52, opening='archive', profiles='varied', map_version=3)
                g.act(dict(type='order', id='archive/permit'))
                g.people['林禾']['trust'].update({'雪莉':40, '档案值班员':57, '市长':65})
                if via == 'relay':
                    g.act(dict(type='letter', to='雪莉', text='请转告林禾：“照片原件不准外借。”'))
                else:
                    g.act(dict(type='letter', to='林禾', text='照片原件不准外借。'))
                while g.minute < 11 * 60 + 45:
                    g._step()
                g.decider = verify_first
                while g.minute < 12 * 60 + 30:
                    g._step()
                self.assertTrue(any(e.get('archiveAct') == 'verification' for e in g.data['log']))
                g.decider = None
                g.act(dict(type='advance', target='shift'))
                self.assertEqual(any(e.get('archiveAct') == 'pickup' for e in g.data['log']), via == 'relay')

    def test_acknowledging_a_personal_instruction_quotes_the_mayors_words_with_their_original_scope(self):
        from bunker.pixel.campaign import Campaign
        for name in ('林禾', '档案值班员'):
            g = Campaign(52, opening='archive', profiles='varied', map_version=3)
            text = '原件留柜，先别借给下楼吃午饭的人。'
            g.act(dict(type='letter', to=name, text=text))
            while g.data['pending']:
                g._step()
            letter = g.snapshot()['inbox'][-1]
            self.assertIn('“'+text+'”', letter['text'])
            self.assertNotIn('要带出去，请先问我', letter['text'])

    def test_a_plain_no_to_the_keepers_exception_request_is_understood_once_and_reopens_their_choice(self):
        from bunker.pixel.campaign import Campaign

        g = Campaign(1, opening='archive', map_version=3, profiles='varied')
        g.act(dict(type='order', id='archive/hold'))
        while g.minute < 12 * 60:
            g._step()
        question = next(e for e in g.snapshot()['inbox'] if e.get('archiveAct') == 'request')
        g.act(dict(type='letter', to=question['from'], text='不行。', replyTo=question['id']))
        g.act(dict(type='advance', target='shift'))
        doc = next(e for e in g.data['log'] if e['from'] == '市长' and e.get('replyTo') == question['id'])
        self.assertEqual(doc.get('archiveAct'), 'instruction')
        resolutions = [e for e in g.data['log'] if e.get('archiveAct') == 'choice' and
                       e['inputs']['正在处理'] == '安排合影原件' and int(e['id'][1:]) > int(doc['id'][1:])]
        self.assertEqual(len(resolutions), 1)
        self.assertNotIn('写信请市长批准外借', resolutions[0]['inputs']['可选行动'])
        self.assertGreaterEqual(len({e['text'] for e in g.data['log'] if e.get('archiveAct') == 'choice'}), 2)
        self.assertEqual(sum(e.get('archiveAct')=='request' for e in g.data['log']), 1)

    def test_a_warning_written_before_pickup_but_read_afterwards_is_not_prior_knowledge(self):
        from bunker.pixel.campaign import Campaign

        g = Campaign(52, opening='archive', map_version=3, profiles='varied')
        g.act(dict(type='order', id='archive/permit'))
        while g.minute < 13 * 60:
            g._step()
        courier = g.data['archiveLoan']['peer']
        g.people[courier]['energy'] = 40
        g.act(dict(type='letter', to=courier, text='别把照片带出档案室。'))
        g.act(dict(type='advance', target='shift'))
        pickup = next(e for e in g.data['log'] if e.get('archiveAct') == 'pickup')
        self.assertEqual(pickup['time'], '13:15')
        g.act(dict(type='letter', to=courier, text='你取合影之前，知道原件不准外借吗？'))
        while g.data['pending']:
            g._step()
        answer = g.snapshot()['inbox'][-1]
        self.assertIn('没有收到', answer['text'])
        read = next(e for e in g.data['log'] if e.get('archiveAct') == 'read_mail' and
                    e['from'] == courier and '别把照片' in e['text'])
        self.assertEqual(read['time'], '13:30')

    def test_late_private_permission_receives_an_explicit_reply_about_the_closed_window(self):
        from bunker.pixel.campaign import Campaign

        g = Campaign(1, opening='archive', map_version=3, profiles='varied')
        g.act(dict(type='order', id='archive/hold'))
        while g.minute < 15 * 60 + 45:
            g._step()
        g.act(dict(type='letter', to='档案值班员', text='我准许外借照片。'))
        while g.data['pending']:
            g._step()
        answer = g.snapshot()['inbox'][-1]
        self.assertIn('截止', answer['text'])
        self.assertEqual(g.data['archiveLoan']['policy'], 'hold')

    def test_open_book_can_trace_the_actual_chain_from_a_view_back_to_the_custodians_private_request(self):
        state = self.start(52)
        self.session.action(dict(type='order', id='archive/hold'))
        state = self.session.action(dict(type='advance', target='shift'))
        records = {e['id']:e for e in self.session.secret_history(state['revision'])}
        entry = next(e for e in records.values() if e.get('archiveAct') == 'view')
        self.assertIn('place', entry)
        chain = []
        while entry.get('because'):
            entry = records[entry['because']]
            chain.append(entry['archiveAct'])
        self.assertIn('errand', chain)
        self.assertIn('pickup', chain)
        self.assertFalse(any(e.get('archiveAct') == 'errand' for e in state['events']))

    def test_keeper_who_hasnt_seen_a_silent_return_still_asks_the_last_borrower(self):
        from bunker.pixel.campaign import Campaign

        g = Campaign(52, opening='archive', profiles='varied', map_version=3)
        g.act(dict(type='order', id='archive/hold'))
        while g.minute < 16 * 60 + 30:
            g._step()
        returned = next(e for e in g.data['log'] if e.get('archiveAct') == 'return')
        self.assertIsNone(g.data['archiveLoan']['holder'])
        self.assertNotIn('档案值班员', (returned['from'], returned['to']))
        g.act(dict(type='letter', to='档案值班员', text='请把照片原件送回档案室，送到了告诉我。'))
        while g.minute < 17 * 60 + 30:
            g._step()
        chase = next(e for e in g.data['log'] if e.get('archiveAct') == 'recall')
        confirmation = next(e for e in g.data['log'] if e.get('archiveAct') == 'returned')
        relay = next(e for e in g.snapshot()['inbox'] if e.get('archiveAct') == 'return_news')
        self.assertEqual(chase['to'], returned['from'])
        self.assertEqual(confirmation['because'], returned['id'])
        self.assertEqual(relay['because'], confirmation['id'])
        self.assertIn('来信', relay['text'])
        self.assertEqual(sum(e.get('archiveAct') == 'return' for e in g.data['log']), 1)
        g.act(dict(type='letter', to='档案值班员', text='现在照片原件在哪？你亲自清点过吗？'))
        while g.data['pending']:
            g._step()
        answer = g.snapshot()['inbox'][-1]
        self.assertEqual(answer['because'], confirmation['id'])
        self.assertIn('来信', answer['text'])
        self.assertIn('清点', answer['text'])

    def test_mayor_can_follow_the_actual_recipient_and_ask_the_owner_about_provenance(self):
        from bunker.pixel.campaign import Campaign
        g = Campaign(52, opening='archive', profiles='varied', map_version=3)
        g.act(dict(type='order', id='archive/hold'))
        g.act(dict(type='advance', target='shift'))
        def ask(name, text):
            g.act(dict(type='letter', to=name, text=text))
            while g.data['pending']:
                g._step()
            return g.snapshot()['inbox'][-1]
        letter = ask('档案值班员', '你写信找过谁去取照片？')
        self.assertIn('林禾', letter.get('mentionedResidents', []))
        self.assertNotIn('卢青', letter.get('mentionedResidents', []))
        attribution = ask('林禾', '这张合影是谁家的？你为什么把它交给档案室？')
        self.assertEqual(attribution['because'], g.data['archiveLoan']['source'])
        self.assertIn('我家', attribution['text'])
        self.assertIn('辨认', attribution['text'])
        view = ask('卢青', '原件是你从柜子里亲手拿的？照片是不是你送回的？')
        self.assertIn('没从柜里取', view['text'])
        self.assertIn('林禾', view['text'])
