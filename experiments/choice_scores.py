"""Measure Qwen's likelihood of the exact legal action labels at a recorded decision."""
import argparse
import json
import math
from pathlib import Path

from reader_report import ROOT
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder
from bunker.tools.replay import read_events
from bunker.simulation.world import READER


def recorded_decision(path, number):
    with path.open() as source:
        records = list(read_events(source))
    start = next((r for r in records if r["event"] == "start"), {})
    if start.get("model") != MODEL_ID or start.get("revision") != MODEL_REVISION:
        raise ValueError(f"{path} 使用了不同的模型或权重版本")
    choice = next(
        (
            r
            for r in records
            if r["event"] == "resident_decision"
            and "raw" in r
            and (
                r["seq"] == number
                if number is not None
                else r["resident"] == READER and r.get("occasion") == "处理雪莉的核实来信"
            )
        ),
        None,
    )
    if choice is None:
        raise ValueError(f"{path} 缺少要查的模型决策")
    prompt = next(
        r
        for r in reversed(records)
        if r["seq"] < choice["seq"]
        and r["event"] == "action_input"
        and r["resident"] == choice["resident"]
        and r["time"] == choice["time"]
    )
    return choice, prompt["messages"]


def scores(local, messages, options):
    import mlx.core as mx

    tokenizer = local.tokenizer
    prefix = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True)
    if hasattr(prefix, "input_ids"):
        prefix = prefix.input_ids
    eos = list(tokenizer.eos_token_ids)
    result = {}
    for text in options:
        ids = tokenizer.encode(text, add_special_tokens=False)
        batch = mx.array([list(prefix) + ids])
        logits = local.model(batch)[0, len(prefix) - 1 :].astype(mx.float32)
        logprobs = logits - mx.logsumexp(logits, axis=-1, keepdims=True)
        labels = logprobs[mx.arange(len(ids)), mx.array(ids)]
        stop = mx.logsumexp(logprobs[-1, mx.array(eos)])
        result[text] = dict(tokens=len(ids), logp=(mx.sum(labels) + stop).item())
    largest = max(x["logp"] for x in result.values())
    total = sum(math.exp(x["logp"] - largest) for x in result.values())
    for x in result.values():
        x["relative"] = math.exp(x["logp"] - largest) / total
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+", type=Path)
    parser.add_argument("--decision", type=int)
    parser.add_argument("--write", type=Path)
    args = parser.parse_args()
    choices = [recorded_decision(p, args.decision) for p in args.logs]
    model = load_responder()
    output = []
    for path, (decision, messages) in zip(args.logs, choices):
        result = scores(model, messages, decision["options"])
        row = dict(
            file=path.name,
            decision=decision["seq"],
            model=MODEL_ID,
            revision=MODEL_REVISION,
            scores=result,
            observed_raw=decision["raw"],
            observed_action=decision["action"],
        )
        output.append(row)
        print(path.name, decision["resident"], decision["time"], flush=True)
        for name, stats in result.items():
            print(f"  {name}　{stats['tokens']} 个词元　对数概率 {stats['logp']:.3f}　候选内权重 {stats['relative']:.2%}")
        print("  记录到的实际输出：" + decision["raw"])
    if args.write:
        args.write.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
