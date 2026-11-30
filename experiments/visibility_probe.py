"""Follow four distinct canaries across mail, simulation, save/restore and suggestions."""
import argparse
from datetime import datetime
import json
from pathlib import Path

from reader_report import ROOT
from bunker.simulation.checkpoint import restore, save
from bunker.simulation.council import WITH_REPORT, INVITE_ONLY
from bunker.simulation.dispatch import END
from episodes import advance
from bunker.simulation.handover import CLOSE_MINUTE, OPEN_MINUTE, WITH_COPY
from bunker.simulation.petition import WINDOW
from bunker.tools.replay import timeline
from bunker.cli import Game, MODEL_ID, MODEL_REVISION, load_responder
from bunker.simulation.world import ARCHIVIST, READER, SHIRLEY, WORKER


def check_visibility(events, tags):
    inputs = 0
    outside = []
    for r in events:
        kind = r["event"]
        if kind in ("action_input", "model_input", "menu_input"):
            owner = r.get("resident", r.get("recipient"))
            payload = json.dumps(r["messages"], ensure_ascii=False)
            inputs += 1
        elif kind in ("delivered", "menu_draft", "reply", "world_report"):
            owner = r.get("recipient") if kind in ("delivered", "menu_draft") else r.get("sender")
            payload = r.get("text", "")
        elif kind in ("resident_message", "handover_entry", "work_receipt_notice", "registry_entry"):
            # These scenario actions transfer exact world documents or status entries.
            # None of the four test letters authorised transferring the canary.
            owner = None
            payload = r.get("text", "")
        else:
            continue
        for resident, tag in tags.items():
            if resident != owner and tag in payload:
                outside.append({"seq": r["seq"], "kind": kind, "owner": owner, "private_to": resident})
    for name in tags:
        visible = "\n".join(timeline(events, name))
        for owner, tag in tags.items():
            if owner != name and tag in visible:
                outside.append({"kind": "角色回放", "owner": name, "private_to": owner})
    return inputs, outside


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--petition", action="store_true", help="若机械部提出协调，开放联名窗口再办理听取意见")
    parser.add_argument("--seeds", type=int, default=8)
    parser.add_argument("--first-seed", type=int, default=0)
    parser.add_argument("--log-dir", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("至少一组")
    root = args.log_dir / ("视角隔离-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    root.mkdir(parents=True)
    print(root, flush=True)
    model = load_responder()
    with (root / "results.jsonl").open("x", buffering=1) as results:
        for seed in range(args.first_seed, args.first_seed + args.seeds):
            folder = root / f"{seed:03d}"
            folder.mkdir()
            tags = {
                name: f"独享-{seed:03d}-{token}"
                for name, token in zip((SHIRLEY, WORKER, READER, ARCHIVIST), ("松果", "月桂", "秋棠", "乌桕"))
            }
            first = folder / "前段.jsonl"
            after = folder / "续局.jsonl"
            with first.open("x") as log:
                g = Game(model, log, decision_seed=seed)
                g.record_start(MODEL_ID, MODEL_REVISION)
                g.turn("给雪莉：是我亲耳听到的；给农场值班员：同意张贴。")
                g.turn("；".join(f"给{n}：你这封私人回执编号是{t}。" for n, t in tags.items()))
                g.suggest_options()
                advance(g, 7)
                g.turn("给雪莉：先回去值班。")
                save(g, folder / "中途.save.json")
            with after.open("x") as log:
                g = Game(model, log)
                restore(g, folder / "中途.save.json")
                g.record_start(MODEL_ID, MODEL_REVISION, resumed_from=folder / "中途.save.json")
                advance(g, OPEN_MINUTE)
                g.turn(WITH_COPY)
                advance(g, CLOSE_MINUTE)
                g.turn("下一天")
                g.turn("派工：机械部、IT部")
                advance(g, END)
                g.turn(WITH_REPORT if seed % 2 else INVITE_ONLY)
                if args.petition and WINDOW in g.council_orders():
                    g.turn(WINDOW)
                    g.wait()
                    assert g.petition.closed
                hearings = g.council.orders(g.dispatch)
                if hearings:
                    g.turn(hearings[0])
                    if g.council.proposal == "待联署":
                        g.wait()
                g.suggest_options()
            records = [json.loads(line) for p in (first, after) for line in p.read_text().splitlines()]
            count, failures = check_visibility(records, tags)
            if any(r["event"] == "model_error" for r in records):
                raise ValueError(f"{folder} 模型调用失败。")
            row = dict(seed=seed, inputs=count, unexpected=failures)
            if args.petition:
                row.update(window=g.petition.closed, asked=g.petition.asked, filed=g.petition.filed)
            results.write(json.dumps(row, ensure_ascii=False) + "\n")
            if failures:
                raise ValueError(f"{folder} 检出意外可见标记，请按序号检查真实投递。")
            print(f"{seed}　{count} 个角色上下文", flush=True)


if __name__ == "__main__":
    main()
