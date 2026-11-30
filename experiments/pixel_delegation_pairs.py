"""Repeat paired local-model choices from the same D1 mailbox and check actual delivery."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from choice_scores import scores
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, action_text, load_responder, split_priority
from bunker.pixel.campaign import Campaign
from bunker.pixel.delegation import DECLINE, EARLY, LATER


REQUEST = '请在午间前替我转告孟兰：把蓝布包放到资料室第二层架上'
OPTIONS = (EARLY, LATER, DECLINE)
CASES = {'baseline': (53, 0, 58), 'strained': (27, 3, 24)}
FACTS = ('对市长的信任', '欠休班数', '精力')


def run(path, count, menu):
    start = perf_counter()
    model = load_responder()
    game = Campaign(18)
    person = game.people['江柏']
    assert (person['trust']['市长'], person['debt'], person['energy']) == CASES['baseline']
    game.act({'type':'letter', 'to':'江柏', 'text':REQUEST})
    checkpoint = game.dump()
    mixtures = {}
    with path.open('x', encoding='utf-8', buffering=1) as out:
        def write(record):
            out.write(json.dumps(record, ensure_ascii=False) + '\n')

        write(dict(type='setup', model=MODEL_ID, revision=MODEL_REVISION, temperature=1,
                   world_seed=18, sampling_seeds=[0, count-1], mail=REQUEST, cases=CASES,
                   ordered_facts=FACTS, conditions='same world until the decision; only three personal inputs altered',
                   menu=menu, menu_test='reverse only the action list in the user message', load_seconds=perf_counter()-start))
        for order in ('game','reversed'):
            prompts = {}
            counts = {case:Counter() for case in CASES}
            transitions = Counter()
            for seed in range(count):
                outcomes = []
                for case, values in CASES.items():
                    branch = Campaign.restore(checkpoint)
                    p = branch.people['江柏']
                    p['trust']['市长'], p['debt'], p['energy'] = values
                    sample = {}
                    def choose(messages, _):
                        view = json.loads(messages[1]['content'])
                        assert tuple(view[f] for f in FACTS) == values
                        assert set(view['可选行动']) == set(OPTIONS)
                        if menu == 'historical':
                            # Reconstruct the exact pre-balancing prompt for the original paired run.
                            view['可选行动'] = list(OPTIONS)
                            view['投信时间'] = {label:view['投信时间'][label] for label in (EARLY,LATER)}
                        if order == 'reversed':
                            view['可选行动'].reverse()
                        messages = [messages[0], {'role':'user', 'content':json.dumps(view,ensure_ascii=False)}]
                        if case not in prompts:
                            prompts[case] = messages
                            write(dict(type='model_input', order=order, case=case, messages=messages,
                                       exact_label_scores=scores(model, messages, OPTIONS)))
                        else:
                            assert prompts[case] == messages
                        timestamp = perf_counter()
                        raw = model.sample_action(messages, seed)
                        normalized = action_text(split_priority(raw)[0])
                        sample.update(raw=raw, seconds=perf_counter()-timestamp,
                                      valid=normalized in OPTIONS, choice=normalized if normalized in OPTIONS else None,
                                      prompt_sha256=hashlib.sha256(json.dumps(messages,ensure_ascii=False).encode()).hexdigest())
                        return raw
                    branch.decider = choose
                    branch.act({'type':'advance'})
                    state = branch.act({'type':'advance'})
                    record, = branch.data['delegations']
                    intent = next(e for e in state['events'] if e['id'] == record['intent'])
                    delivery = [e for e in state['events'] if e.get('delegation') == record['source']]
                    assert (record['status']=='sent') == (len(delivery)==1)
                    assert sample['valid'] == (intent['backend']=='本机模型决策')
                    assert not delivery or delivery[0]['because']==intent['id']
                    result = sample['choice'] if sample['valid'] else '格式无效'
                    counts[case][result] += 1
                    outcomes.append(result)
                    write(dict(type='observation',order=order,seed=seed,case=case,**sample,
                               intent=intent,delivery=delivery,status=record['status']))
                transitions[tuple(outcomes)] += 1
            a,b = [json.loads(prompt[1]['content']) for prompt in prompts.values()]
            assert prompts['baseline'][0] == prompts['strained'][0]
            assert {key for key in a if a[key] != b[key]} == set(FACTS)
            counts = {case:dict(counter) for case,counter in counts.items()}
            pairs = {a+' → '+b:n for (a,b),n in transitions.items()}
            mixtures[order] = dict(raw_choice_counts=counts, paired_transitions=pairs)
            print(order, mixtures[order], flush=True)
        elapsed = perf_counter()-start
        write(dict(type='summary', conditions=mixtures, elapsed_seconds=elapsed))
        print(f'{2*count} pairs, {elapsed:.2f} s; {path}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path,help='新建的 JSONL 输出文件')
    parser.add_argument('--pairs',type=int,default=24)
    parser.add_argument('--menu', choices=('historical','stable'), default='historical')
    args=parser.parse_args()
    if args.pairs<1:
        parser.error('--pairs must be positive')
    run(args.output,args.pairs,args.menu)
