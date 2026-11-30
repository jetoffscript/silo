"""从真实终端日志核对同档的两种排班期限并列出实际投递。"""
import argparse
import io
import json
from pathlib import Path

from reader_report import ROOT
from bunker.tools.audit import verify
from bunker.simulation.checkpoint import restore, restore_data, snapshot
from bunker.simulation.game import Game
from bunker.tools.reenact import reenact
from bunker.tools.replay import read_events
from bunker.simulation.term import ONE, THREE


def comparison(archive, paths):
    base = Game(None, io.StringIO())
    restore(base, archive)
    state = snapshot(base)
    yield f"同一份{base.clock()}存档，{len(state['people'])}位居民，行动种子 {base.decision_seed}。"
    yield "原协议由" + "、".join(base.council.pilot_signers) + "签署：试行一班，到点各部门可恢复原班。"
    yield "下列私信属于开发日志。市长在游戏中只看得到自己的通信。"
    starts = []
    draws = {}
    for command, path in zip((ONE, THREE), paths):
        with path.open() as stream:
            rows = list(read_events(stream))
        checked = verify(rows)
        if checked.errors or checked.limits or any(r["event"] == "model_error" for r in rows):
            raise ValueError(f"{path} 有推理或投递异常")
        game, _ = reenact(rows)
        initial = next(r["checkpoint"] for r in rows if r["event"] == "session_restored")
        commands = [r["command"] for r in rows if r["event"] == "command"]
        restore_data(base, initial)
        if snapshot(base) != state or commands != [command] or not game.term.closed:
            raise ValueError("起点、指令或结案状态不符")
        start = rows[0]
        starts.append([start[k] for k in ("model","revision","backend","decision_seed","rules_digest","action_format")])
        if starts[0] != starts[-1]:
            raise ValueError("两局的模型、种子或规则不一致")
        yield "\n" + command
        for e in rows:
            kind = e["event"]
            if kind == "term_issued":
                text = e["text"] + " 收件人：" + "、".join(e["crew"])
            elif kind in ("resident_message","world_report"):
                text = f"{e['sender']} → {e['recipient']}　{e['text']}"
            elif kind in ("term_signature","term_attendance"):
                text = f"{e['resident']}　{e['action']}"
            elif kind == "resident_decision" and "raw" in e:
                key = (e["time"], e["resident"], e["occasion"])
                if draws.setdefault(key, e.get("seed")) != e.get("seed"):
                    raise ValueError("同一行动机会的采样种子不同")
                if not e["fallback"]:
                    continue
                text = f"{e['resident']}　{e['occasion']}：原始输出「{e['raw']}」，采用回退「{e['action']}」。"
            else:
                continue
            yield f"#{e['seq']:03} {e['time']}　{text}"


if __name__ == "__main__":
    folder = ROOT / "examples/排班期限"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=folder)
    folder = parser.parse_args().folder
    for line in comparison(folder / "排班前.save.json", [folder / "一班.jsonl", folder / "三班.jsonl"]):
        print(line)
