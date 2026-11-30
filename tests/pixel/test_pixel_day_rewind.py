import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bunker.pixel.server import Session, StaleWindow


class DayRewindTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.slot = Path(folder.name) / 'manual.json'
        self.session = Session(self.slot, offline=True)

    def act(self, kind, **fields):
        return self.session.action(dict(type=kind, **fields))

    def test_morning_before_first_order_resets_private_mail_and_allows_a_new_order(self):
        morning = self.session.world.dump()
        self.act('order', id='extend')
        self.act('letter', to='雪莉', text='这班先在台上等我。')
        self.act('advance', target='step')
        self.assertNotEqual(self.session.world.dump(), morning)
        back = self.act('rewind', day=1)
        self.assertEqual(back['rewindDays'], [1])
        self.assertEqual(self.session.world.dump(), morning)
        self.assertIsNone(self.session.crossroad)
        self.act('order', id='one')
        self.assertEqual(self.session.world.data['loan_mode'], 'one')
        self.act('rewind', day=1)
        self.assertEqual(self.session.world.dump(), morning)

    def test_repeating_yesterdays_decisions_reproduces_the_same_offline_shift(self):
        def shift():
            self.act('order', id='one')
            self.act('notice', text='交班时把单放在桌上。')
            self.act('advance', target='day')
            self.act('advance', target='shift')
            return self.session.world.dump()

        first = shift()
        self.act('rewind', day=1)
        self.assertEqual(shift(), first)

    def test_fast_forward_through_dawn_and_relaunch_preserve_exact_morning(self):
        self.act('advance', target='shift')
        self.act('save')
        self.act('advance', target='day')
        morning = self.session.world.dump()
        self.act('load')
        later = self.act('advance', target='shift')
        self.assertEqual((later['day'], later['time']), (2, '18:00'))
        self.session = Session(self.slot, offline=True)
        self.assertEqual(self.session.state()['rewindDays'], [2, 1])
        self.act('rewind', day=2)
        self.assertEqual(self.session.world.dump(), morning)
        self.act('advance', target='day')
        with self.assertRaises(ValueError):
            self.act('rewind', day=1)
        self.act('rewind', day=2)
        self.assertEqual(self.session.state()['rewindDays'], [2])
        with self.assertRaises(ValueError):
            self.act('rewind', day=3)
        self.assertEqual(self.act('load')['time'], '18:00')
        self.assertEqual(self.session.state()['rewindDays'], [1])

    def test_rewind_after_defeat_and_reject_stale_second_window(self):
        self.act('new', mode='campaign', seed=18, opening='rupture')
        state = self.act('advance', target='day')
        while not state['outcome']:
            state = self.act('advance', target='day')
        self.assertFalse(state['outcome']['won'])
        cmd = dict(type='rewind', day=state['day'] - 1, expectedRevision=state['revision'], requestId='rewind')
        back = self.session.action(cmd)
        self.assertEqual(self.session.action(cmd), back)
        self.assertIsNone(back['outcome'])
        self.assertEqual((back['seed'], back['time']), (18, '08:00'))
        with self.assertRaises(StaleWindow):
            self.act('order', id='extend', expectedRevision=state['revision'])
        self.act('order', id='water')
        self.assertIsNone(self.act('advance', target='shift')['outcome'])

    def test_old_save_only_offers_mornings_it_witnesses(self):
        self.act('advance', target='step')
        self.slot.write_text(json.dumps(dict(mode='campaign', world=self.session.world.dump())))
        self.assertEqual(self.act('load')['rewindDays'], [])
        self.assertEqual(self.act('advance', target='day')['rewindDays'], [2])
        self.assertEqual(self.act('retry')['rewindDays'], [1])

    def test_failed_auto_save_leaves_both_world_and_mornings_intact(self):
        self.act('advance', target='day')
        before = self.session.dump()
        with patch('bunker.pixel.server.write_checkpoint', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.act('rewind', day=1)
        self.assertEqual(self.session.dump(), before)
