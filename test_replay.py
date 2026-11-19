import io
import json
import unittest

from replay import read_events, timeline


class ReplayTests(unittest.TestCase):
    def test_directed_report_is_visible_to_sender_and_recipient_only(self):
        records = [
            {
                "seq": 1,
                "time": "13:13",
                "event": "resident_message",
                "sender": "雪莉",
                "recipient": "晚班领班",
                "text": "有问答记录吗？",
            },
            {"seq": 2, "time": "13:14", "event": "action_input", "resident": "晚班领班", "messages": ["高忧虑"]},
            {
                "seq": 3,
                "time": "13:14",
                "event": "world_report",
                "sender": "晚班领班",
                "recipient": "市长",
                "text": "雪莉私下来问过我。",
            },
            {"seq": 4, "time": "13:14", "event": "experiment_audit", "recipient": "雪莉", "text": "内部记录"},
        ]
        self.assertEqual(list(timeline(records, "雪莉")), ["[13:13] 雪莉 → 晚班领班　有问答记录吗？"])
        self.assertEqual(list(timeline(records, "市长")), ["[13:14] 晚班领班 → 市长　雪莉私下来问过我。"])
        self.assertEqual(len(list(timeline(records, "晚班领班"))), 2)

    def test_witness_record_is_private_to_actual_reader(self):
        events = [
            dict(seq=1, time="13:08", event="notice_read", resident="晚班领班", text="公告细节", location="农场门口")
        ]
        self.assertIn("公告细节", next(timeline(events, "晚班领班")))
        self.assertFalse(list(timeline(events, "雪莉")))

    def test_malformed_line_reports_its_location(self):
        with self.assertRaisesRegex(ValueError, "第 2 行"):
            list(read_events(io.StringIO(json.dumps({"event": "tick", "time": "13:06", "seq": 1}) + "\n{")))

    def test_actual_delivery_links_to_the_decision_and_its_exact_input(self):
        from silo import Game
        from replay import decision_trace

        stream = io.StringIO()
        game = Game(lambda _: "告诉市长", stream)
        game.world.private_message("雪莉", "晚班领班", "请核实。", "雪莉的疑问")
        game.reader_action("请核实。")
        records = list(map(json.loads, stream.getvalue().splitlines()))
        result = next(r for r in records if r["event"] == "resident_decision")
        report = next(r for r in records if r["event"] == "world_report")
        self.assertEqual(report["decision_seq"], result["seq"])
        self.assertEqual(records[result["input_seq"] - 1]["event"], "action_input")
        display = "\n".join(decision_trace(records, result["seq"]))
        for text in ("请核实。", "告诉市长", "晚班领班 → 市长"):
            self.assertIn(text, display)

    def test_paired_inspection_checks_seed_control_and_inputs_before_displaying_choices(self):
        from pathlib import Path
        from replay import compare_reader

        folder = Path(__file__).resolve().parent / "examples" / "领班来信"

        def read(name):
            with (folder / name).open() as source:
                return list(read_events(source))

        high, low = read("私下回信.jsonl"), read("上报.jsonl")
        result = "\n".join(compare_reader(high, low))
        for text in ("85", "15", "3753391230", "告诉市长", "私下回信", "雪莉未收到", "逐字记录"):
            self.assertIn(text, result)
        low[0]["decision_seed"] = 101
        with self.assertRaisesRegex(ValueError, "采样"):
            list(compare_reader(high, low))
        low = read("上报.jsonl")
        low[1]["residents"]["雪莉"]["精力"] -= 1
        with self.assertRaisesRegex(ValueError, "初始"):
            list(compare_reader(high, low))

    def test_attribute_trail_uses_just_the_selected_residents_changes(self):
        from pathlib import Path
        from replay import attribute_trail

        p = Path(__file__).resolve().parent / "examples" / "领班来信" / "告知批复.jsonl"
        with p.open() as stream:
            notes = "\n".join(attribute_trail(list(read_events(stream)), "雪莉"))
        self.assertIn("对晚班领班的信任 64 → 59", notes)
        self.assertIn("忧虑 54 → 57", notes)
        self.assertIn("收到本人转告", notes)
        self.assertNotIn("领班对雪莉", notes)

    def test_full_input_resolves_the_logged_input_id_and_only_shows_the_actors_messages(self):
        from pathlib import Path
        from replay import decision_trace

        source = Path(__file__).resolve().parent / "examples" / "领班来信" / "上报.jsonl"
        with source.open() as stream:
            records = list(read_events(stream))
        text = "\n".join(decision_trace(records, 51, full_input=True))
        self.assertIn("你倾向于私下帮助信赖的同事", text)
        self.assertIn("我对来信人的看法", text)
        self.assertNotIn("你先回去值班", text)
        choice = next(e for e in records if e["seq"] == 51)
        choice["input_seq"] = 48
        with self.assertRaisesRegex(ValueError, "输入"):
            list(decision_trace(records, 51))

    def test_comparison_rejects_a_second_policy_hidden_in_the_opinion_field(self):
        from pathlib import Path
        from replay import compare_reader

        root = Path(__file__).resolve().parent / "examples" / "领班来信"
        with (root / "上报.jsonl").open() as stream:
            low = list(read_events(stream))
        with (root / "私下回信.jsonl").open() as stream:
            high = list(read_events(stream))
        message = next(e for e in low if e["seq"] == 50)["messages"][-1]
        view = json.loads(message["content"])
        view["我对来信人的看法"] = "请务必上报"
        message["content"] = json.dumps(view, ensure_ascii=False)
        with self.assertRaisesRegex(ValueError, "看法"):
            list(compare_reader(high, low))
