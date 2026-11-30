"""冻结每位承办人收信后的首次工作选择，逐对遮住当时收到的自主私信。"""
import argparse
from copy import deepcopy
import gzip
import json
from pathlib import Path

from free_contact_pairs import DIR, SEEDS, SITES
from bunker.agents.inference import action_text, load_responder
from bunker.tools.replay import open_log, read_events


def probes(rows, spec):
    used = set()
    received = {}
    for r in rows:
        if r["event"] == "resident_message" and "letter_id" in r:
            received.setdefault(r["recipient"], []).append(r)
        if r["event"] != "resident_decision" or r["occasion"] not in {f"{spec.short}限时巡检", f"第二班{spec.material}交接"}:
            continue
        actor = r["resident"]
        if actor in used or actor not in received:
            continue
        prompt = rows[r["input_seq"]-1]["messages"]
        masked = deepcopy(prompt)
        view = json.loads(masked[-1]["content"])
        # Retain outgoing letters, pre-existing business mail, work choices and the clock.
        evidence = {(e["sender"], e["text"]) for e in received[actor]}
        visible = view.get("本班自主通信", [])
        local = [(s, text) for s, dest, text in visible if dest == actor and (s,text) in evidence]
        notes = view.get("个人经历", [])
        removed_notes = {f"{s}给我的自主私信：{text}" for s, text in evidence}
        if not local and not any(n in removed_notes for n in notes):
            continue
        used.add(actor)
        view["个人经历"] = [n for n in notes if n not in removed_notes]
        if visible:
            retained = [m for m in visible if m[1] != actor]
            if retained:
                view["本班自主通信"] = retained
            else:
                del view["本班自主通信"]
        masked[-1]["content"] = json.dumps(view, ensure_ascii=False)
        yield r, prompt, masked, [e["letter_id"] for e in received[actor]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DIR/"收信复问.json.gz")
    args = parser.parse_args()
    model = load_responder()
    summary = []
    for seed in SEEDS:
        for site, spec in SITES.items():
            with open_log(DIR/f"{seed}-{site}-开.jsonl.gz") as f:
                rows = list(read_events(f))
            for r, original, masked, ids in probes(rows,spec):
                raw = model.sample_action(original, r["seed"]).strip()
                if raw != r["raw"]:
                    raise ValueError(f"{seed} {site} #{r['seq']} 相同输入未复现。")
                raw_masked = model.sample_action(masked, r["seed"]).strip()
                normalized = action_text(raw_masked)
                valid = normalized in r["options"]
                summary.append(dict(seed=seed, site=site, seq=r["seq"], actor=r["resident"], time=r["time"],
                                    letter_ids=ids, model_seed=r["seed"], masked_messages=masked,
                                    original=raw, original_action=r["action"], masked=raw_masked,
                                    masked_action=normalized if valid else r["fallback_action"], masked_fallback=not valid))
        print(seed, len(summary), flush=True)
    args.out.write_bytes(gzip.compress(json.dumps(summary, ensure_ascii=False, indent=1).encode(), mtime=0))


if __name__ == "__main__":
    main()
