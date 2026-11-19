import unittest

from audit import verify


def rec(n, kind, **data):
    return dict(seq=n, time="第 1 天 13:14", event=kind, **data)


class AuditTests(unittest.TestCase):
    def test_forwarding_requires_an_actual_choice_and_matching_inbound_letter(self):
        source = rec(1, "resident_message", sender="雪莉", recipient="晚班领班", text="请核实。")
        view = rec(
            2,
            "action_input",
            resident="晚班领班",
            messages=[{"role": "user", "content": '{"私信":"请核实。","可选行动":["告诉市长","先不回","私下回信"]}'}],
        )
        choice = rec(
            3,
            "resident_decision",
            resident="晚班领班",
            occasion="处理雪莉的核实来信",
            options=["告诉市长", "先不回", "私下回信"],
            action="告诉市长",
            raw="告诉市长",
            fallback=False,
        )
        report = rec(
            4,
            "world_report",
            sender="晚班领班",
            recipient="市长",
            source="雪莉给晚班领班的私信",
            quote="请核实。",
            text="市长，雪莉私下问我：「请核实。」",
        )
        self.assertFalse(verify([source, view, choice, report]).errors)
        self.assertTrue(verify([source, view, {**choice, "action": "先不回"}, report]).errors)
        self.assertTrue(verify([source, view, choice, {**report, "quote": "未投递的暗号"}]).errors)

    def test_restored_logs_mark_unknown_earlier_facts(self):
        data = [rec(1, "session_restored", source="旧存档"), rec(2, "notice_read", resident="雪莉")]
        result = verify(data)
        self.assertFalse(result.errors)
        self.assertTrue(result.limits)

    def test_unearned_document_and_invalid_sequence_are_rejected(self):
        result = verify([rec(1, "notice_read", resident="雪莉"), rec(1, "tick")])
        self.assertGreaterEqual(len(result.errors), 2)

    def test_resume_can_authenticate_the_outstanding_inquiry_from_its_checkpoint(self):
        import io
        import json
        from game import Game
        from world import READER, SHIRLEY
        tape = io.StringIO()
        game=Game(lambda _: "告诉市长",tape)
        game.world.private_message(SHIRLEY,READER,"请核实。","来信")
        game.pending_reader_inquiry=("请核实。",1)
        tape.seek(0)
        tape.truncate()
        game.seq=0
        game.record_start("测试","固定",resumed_from="已保存")
        game.wait()
        records=list(map(json.loads,tape.getvalue().splitlines()))
        check=verify(records)
        self.assertFalse(check.errors or check.limits)
        first=next(r for r in records if r["event"]=="session_restored")
        first["checkpoint"]["pending_inquiry"]=["另一封信",1]
        check=verify(records)
        self.assertTrue(check.errors)

    def test_false_causal_pointers_are_rejected_even_when_the_visible_text_matches(self):
        from game import Game
        from world import READER, SHIRLEY
        import io,json
        stream=io.StringIO()
        game=Game(lambda _: "告诉市长",stream)
        game.world.private_message(SHIRLEY,READER,"有据吗？","测试")
        game.reader_action("有据吗？")
        records=list(map(json.loads,stream.getvalue().splitlines()))
        decision=next(r for r in records if r["event"]=="resident_decision")
        report=next(r for r in records if r["event"]=="world_report")
        self.assertFalse(verify(records).errors)
        original=decision["input_seq"]
        decision["input_seq"]=original+1
        self.assertTrue(verify(records).errors)
        decision["input_seq"]=original
        report["decision_seq"]=original
        self.assertTrue(verify(records).errors)

    def test_pilot_roster_requires_a_proposal_delivered_to_every_signing_peer(self):
        from pathlib import Path
        from replay import read_events
        path=Path(__file__).resolve().parent/"examples"/"两日交班"/"雪莉提出试行一班.jsonl"
        with path.open() as source:
            rows=list(read_events(source))
        self.assertFalse(verify(rows).errors)
        message=next(r for r in rows if r.get("source")=="联班修订案")
        message["recipient"]=message["sender"]
        self.assertTrue(verify(rows).errors)

    def test_named_minutes_must_reference_all_the_corresponding_ballots(self):
        import json
        from pathlib import Path
        p=Path(__file__).resolve().parent/"examples"/"两日交班"/"雪莉提出试行一班.jsonl"
        rows=list(map(json.loads,p.read_text().splitlines()))
        minutes=next(r for r in rows if r.get("source")=="具名议事纪要")
        votes=[r["seq"] for r in rows if r.get("occasion")=="三层议事"]
        minutes["decision_seqs"]=votes
        self.assertFalse(verify(rows).errors)
        minutes["decision_seqs"]=[19]
        self.assertTrue(verify(rows).errors)

    def test_shipped_traces_can_be_audited_and_reexecuted_without_loading_a_model(self):
        from pathlib import Path
        from audit import check_examples
        result = check_examples(Path(__file__).resolve().parent/"examples")
        self.assertGreaterEqual(len(result),8)
        self.assertTrue(all(row["errors"]==0 for row in result))
