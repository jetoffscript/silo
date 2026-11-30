import tempfile
import unittest
from pathlib import Path

from bunker.pixel.server import Session


class ResidentNotebooks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.session = Session(Path(folder.name) / 'slot.json')

    def test_opening_a_notebook_never_transfers_letters_or_moves_people(self):
        s = self.session
        s.action(dict(type='new',mode='campaign',seed=18))
        s.action(dict(type='letter',to='雪莉',text='我把蓝扣子的编号写给你。'))
        world = s.world.dump()
        own = s.notebook('雪莉', s.rev)
        stranger = s.notebook('江柏', s.rev)
        self.assertTrue(any('蓝扣子' in entry['text'] for entry in own['entries']))
        self.assertFalse(any('蓝扣子' in entry['text'] for entry in stranger['entries']))
        self.assertEqual(s.world.dump(), world)
        s.action(dict(type='perspective',value='mayor'))
        with self.assertRaises(PermissionError):
            s.notebook('雪莉', s.rev)

    def test_reading_time_is_when_the_resident_reached_the_board(self):
        s = self.session
        s.action(dict(type='new',mode='campaign',seed=18))
        s.action(dict(type='notice', postedAt='下层换班板', text='蓝钥匙改挂东钩。'))
        while s.world.hour < 16:
            s.action(dict(type='advance',target='step'))
        reads = [e for e in s.world.data['log'] if '读到市长署名' in e['text'] and '蓝钥匙' in e['text']]
        self.assertTrue(reads)
        visit = reads[0]
        book = s.notebook(visit['from'], s.rev)
        row = next(row for row in book['entries'] if '读到市长的原文' in row['text'] and '蓝钥匙' in row['text'])
        self.assertEqual(row['time'], visit['time'])
        self.assertGreater(row['time'], '08:00')

    def test_decision_input_stays_with_the_messenger_and_survives_a_restore(self):
        from bunker.pixel.campaign import Campaign
        from bunker.pixel.notebook import resident_notebook
        import json
        for raw, route in [('尽快投信', '模型选定'), ('擅自发一份全层通告', '模型选择无效')]:
            game = Campaign(18)
            seen = []
            game.decider = lambda messages, _: seen.append(json.loads(messages[-1]['content'])) or raw
            game.act(dict(type='letter', to='江柏', text='请在中午前转告孟兰：“钥匙收齐了。”'))
            game.act(dict(type='advance'))
            game = Campaign.restore(game.dump())
            def decisions(name):
                return [row['decision'] for row in resident_notebook(game, name)['entries'] if 'decision' in row]
            decision, = decisions('江柏')
            self.assertEqual(decision['inputs'], seen[0])
            self.assertEqual(decision['route'], route)
            self.assertIn(decision['selected'], seen[0]['可选行动'])
            self.assertFalse(decisions('孟兰'))
            self.assertNotIn('投信时间', json.dumps(game.snapshot(), ensure_ascii=False))

    def test_shift_uses_only_the_selected_residents_correspondence(self):
        s = self.session
        own = s.notebook('雪莉', s.rev)
        self.assertEqual(own['name'], '雪莉')
        self.assertEqual(own['priority'], s.world.game.world.people['雪莉'].priority)
        self.assertTrue(own['entries'])
        self.assertFalse(any(entry.get('kind') == 'letter' and '雪莉' not in
                             (entry.get('from'), entry.get('to')) for entry in own['entries']))
