"""Paired, local-only comparison of record identifiers and readable menu choices."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, action_text, load_responder, split_priority
from bunker.simulation.world import ROSTER


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--seeds', type=int, default=32)
    args = parser.parse_args()
    model = load_responder()
    prompt = '你是地堡居民。有人在桌边问起一件事。只根据自己的记录决定读哪一份、说明没有核实，或先听别人说。只输出一个可选行动。'
    fact = '在下层换班板读到三部门代表的原文：三层约定：检修可以借调一班，晚班归原岗。续借要记轮休；泵房和水渠各留一把市政钥匙。'
    context = dict(本人='苏牧', 岗位=ROSTER['苏牧']['岗位'], 侧重=ROSTER['苏牧']['初始属性']['工作侧重'], 地点='中层食堂')
    # Only the copied sheet and its name in the choice menu vary. Both questions
    # are asked in the same order with the same sample seeds.
    results = {}
    with args.output.open('x', encoding='utf-8', buffering=1) as out:
        def emit(row):
            print(json.dumps(row, ensure_ascii=False), file=out)
        emit(dict(type='setup', model=MODEL_ID, revision=MODEL_REVISION, seeds=args.seeds, temperature=1))
        for issue, question in [('relevant','碰头商量夜班的钥匙该归谁。'), ('unrelated','碰头商量下工后哪处灯最暗。')]:
            for wording, label in [('id','读出c2'),('meaning','念出我读过的借班约定')]:
                options = ['先听别人说', label, '说明我没有核实']
                payload = dict(context, 桌上的问题=question, 我可以公开的记录={label:fact}, 可选行动=options)
                messages = [dict(role='system',content=prompt),dict(role='user',content=json.dumps(payload,ensure_ascii=False))]
                emit(dict(type='model_input', issue=issue, wording=wording, messages=messages))
                counts = Counter()
                for seed in range(args.seeds):
                    raw = model.sample_action(messages, seed)
                    normalized = action_text(split_priority(raw)[0])
                    result = 'read' if normalized == label else normalized if normalized in options else 'invalid'
                    counts[result] += 1
                    emit(dict(type='sample', issue=issue, wording=wording, seed=seed, raw=raw, parsed=result))
                results[(issue,wording)] = dict(counts)
        emit(dict(type='summary', counts={a+'/'+b:v for (a,b),v in results.items()}))
    for pair, counts in results.items():
        print(pair, counts)


if __name__ == '__main__':
    main()
