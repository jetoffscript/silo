from bunker.paths import ROOT
import io
import json
import unittest

from bunker.simulation.game import Game
from bunker.tools.reenact import reenact


class ReenactTests(unittest.TestCase):
    def recorded(self):
        tape = io.StringIO()
        g = Game(lambda _: "追问市长", tape)
        g.emit("start", decision_seed=None, decision_priorities=g.decision_priorities)
        g.emit(
            "world_start",
            residents={n: {"location": p.location, **p.attributes()} for n, p in g.world.people.items()},
        )
        g.turn("给雪莉：是我亲耳听到的；给农场值班员：同意张贴。")
        for _ in range(6):
            g.wait()
        g.turn("给雪莉：先回去值班。")
        return list(map(json.loads, tape.getvalue().splitlines())), g

    def test_recorded_game_can_be_reconstructed_with_no_live_model(self):
        tape, original = self.recorded()
        restored, metrics = reenact(tape)
        self.assertEqual(restored.mayor_mail, original.mayor_mail)
        self.assertEqual(restored.pending_reader_inquiry, original.pending_reader_inquiry)
        self.assertEqual(restored.world.people, original.world.people)
        self.assertEqual(restored.minutes, original.minutes)
        self.assertGreater(metrics["model_calls"], 0)

    def test_modified_prompt_or_delivery_fails_verification(self):
        for event, field in [("delivered", "text"), ("model_input", "messages")]:
            tape, _ = self.recorded()
            first = next(e for e in tape if e["event"] == event)
            first[field] = "被改写" if field == "text" else [{"role": "system", "content": "被改写"}]
            with self.assertRaises(ValueError):
                reenact(tape)

    def test_cut_at_clock_time_contains_no_future_letters(self):
        tape, _ = self.recorded()
        g, _ = reenact(tape, until_minute=4)
        self.assertEqual(g.minutes, 4)
        self.assertFalse(any("先回去值班" in mail["text"] for mail in g.mayor_mail))

    def test_a_resumed_session_can_be_verified_even_if_the_original_save_is_gone(self):
        from bunker.simulation.checkpoint import save, restore
        from pathlib import Path
        from tempfile import TemporaryDirectory

        _, before = self.recorded()
        trace = io.StringIO()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "原存档.json"
            save(before, path)
            resumed = Game(lambda _: "告诉市长", trace)
            restore(resumed, path)
            resumed.record_start("测试模型", "固定版本", resumed_from=path)
            resumed.wait()
        restored, counts = reenact(list(map(json.loads, trace.getvalue().splitlines())))
        self.assertEqual(restored.mayor_mail, resumed.mayor_mail)
        self.assertEqual(restored.world.people, resumed.world.people)
        self.assertGreater(counts["model_calls"], 0)

    def test_fork_after_terminal_read_does_not_redeliver_previously_displayed_mail(self):
        from contextlib import redirect_stdout
        from bunker.cli import show_reports

        tape = io.StringIO()
        game = Game(lambda _: "收到。", tape)
        game.record_start("测试", "固定")
        game.turn("给农场值班员：同意张贴。")
        game.wait()
        with redirect_stdout(io.StringIO()):
            show_reports(game)
        self.assertFalse(game.reports)
        restored, _ = reenact(list(map(json.loads, tape.getvalue().splitlines())))
        self.assertEqual(restored.reports, game.reports)
        self.assertEqual(restored.mayor_mail, game.mayor_mail)

    def test_a_missing_or_mistimed_command_tick_cannot_be_forked(self):
        game = Game(lambda _: "收到。", io.StringIO())
        game.record_start("测试", "固定")
        game.turn("给雪莉：早上好。")
        records = list(map(json.loads, game.log.getvalue().splitlines()))
        self.assertEqual(records[-1]["event"], "tick")
        for changed in (records[:-1], records[:-1] + [{**records[-1], "time": "第 1 天 13:08"}]):
            for minute in (None, 1):
                with self.assertRaisesRegex(ValueError, "时钟"):
                    reenact(changed, until_minute=minute)

    def test_reenact_and_audit_reject_a_valid_but_unrelated_source_decision(self):
        from bunker.tools.audit import verify
        from bunker.tools.replay import read_events

        with (ROOT / "examples" / "两日交班" / "雪莉提出试行一班.jsonl").open() as source:
            rows = list(read_events(source))
        earlier = next(
            e
            for e in rows
            if e["event"] == "resident_decision" and e.get("resident") == "雪莉" and "raw" in e
        )
        effect = next(e for e in rows if e.get("source") == "协调席回执")
        effect["decision_seq"] = earlier["seq"]
        self.assertTrue(verify(rows).errors)
        with self.assertRaisesRegex(ValueError, "因果"):
            reenact(rows)

    def test_new_session_records_engine_identity_without_blocking_equivalent_replays(self):
        tape = io.StringIO()
        g = Game(lambda _: "收到。", tape)
        g.record_start("本地测试模型", "固定")
        g.turn("给雪莉：收到。")
        rows = list(map(json.loads, tape.getvalue().splitlines()))
        self.assertRegex(rows[0]["rules_digest"], r"^sha256:[0-9a-f]{64}$")
        rows[0]["rules_digest"] = "sha256:" + "0" * 64
        replayed, _ = reenact(rows)
        self.assertEqual(replayed.mayor_mail, g.mayor_mail)

    def test_resident_memory_before_and_after_a_private_report_and_a_later_disclosure(self):
        from bunker.tools.reenact import resident_memory
        from bunker.tools.replay import read_events
        from bunker.simulation.world import FOREMAN_DISCLOSURE

        root = ROOT / "examples" / "领班来信"

        def memory(log, minute):
            with (root / log).open() as stream:
                state, _ = reenact(list(read_events(stream)), minute)
            return "\n".join(resident_memory(state, "雪莉"))

        before = memory("上报.jsonl", 8)
        after = memory("上报.jsonl", 9)
        self.assertEqual(before, after)
        self.assertIn("我给晚班领班发出私信", after)
        self.assertNotIn("市长，雪莉私下问我", after)
        self.assertNotIn(FOREMAN_DISCLOSURE, memory("告知批复.jsonl", 9))
        self.assertIn(FOREMAN_DISCLOSURE, memory("告知批复.jsonl", 10))

    def test_early_trace_can_be_checked_against_an_explicit_historical_profile(self):
        from pathlib import Path
        from bunker.simulation.world import DEFAULT_PROFILES

        tape = io.StringIO()
        game = Game(lambda _: "收到。", tape)
        game.record_start("测试", "固定")
        game.turn("给雪莉：请收信。")
        rows = [json.loads(line) for line in tape.getvalue().splitlines()]
        early = [r for r in rows if r["event"] != "world_start"]
        early[0].pop("action_format", None)
        with self.assertRaisesRegex(ValueError, "开局居民属性"):
            reenact(early)
        replayed, _ = reenact(early, legacy_profile=DEFAULT_PROFILES)
        self.assertEqual(replayed.mayor_mail, game.mayor_mail)
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as directory:
            altered = json.loads(DEFAULT_PROFILES.read_text())
            altered["雪莉"]["精力"] -= 1
            path = Path(directory) / "不同属性.json"
            path.write_text(json.dumps(altered, ensure_ascii=False))
            with self.assertRaisesRegex(ValueError, "模型的实际输入"):
                reenact(early, legacy_profile=path)
