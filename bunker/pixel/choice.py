"""Finite choices for the local resident model. The options come from the world.

Each option occupies every label once. The model reads the same resident's
facts in every pass; averaging inside the legal menu reduces letter-position
bias. No generated explanation or text substring is interpreted as consent.
"""
import json
import math
import random
import string


from bunker.agents.inference import action_text, split_priority


def selected_option(raw, choices):
    if not isinstance(raw, str):
        return None
    answer = split_priority(raw)[0].strip()
    if answer in choices:
        return answer
    # With a wrapped API answer, match both sides under the same punctuation rules.
    normalized = action_text(answer)
    matches = [key for key in choices if action_text(key) == normalized]
    return matches[0] if len(matches) == 1 else None


def options_in(messages):
    try:
        request = json.loads(messages[-1]['content'])
        choices = request['可选行动']
    except (ValueError, KeyError, IndexError, TypeError):
        return None
    if not isinstance(choices,list) or not 2 <= len(choices) <= 6:
        return None
    if not all(isinstance(c,str) and c for c in choices) or len(set(choices)) != len(choices):
        return None
    return request,sorted(choices)


def ballots(messages, parsed):
    payload, choices = parsed
    letters = string.ascii_uppercase[:len(choices)]
    system = messages[0]['content'] + '本次在给定字母中选择，仅写该行动对应的一个字母。'
    for i in range(len(choices)):
        rotated = choices[i:]+choices[:i]
        menu = dict(zip(letters,rotated))
        packet = dict(payload,可选行动=menu)
        yield menu, [dict(role='system',content=system),
                     dict(role='user',content=json.dumps(packet,ensure_ascii=False)),
                     dict(role='assistant',content='我选择：')]


def distribution(messages, parsed, next_logits):
    totals = {option:0.0 for option in parsed[1]}
    for menu,prompt in ballots(messages,parsed):
        logits = next_logits(prompt,list(menu))
        center = sum(logits)/len(logits)
        for choice,logit in zip(menu.values(),logits):
            totals[choice] += (logit-center)/len(menu)
    top = max(totals.values())
    weights = {c:math.exp(v-top) for c,v in totals.items()}
    total = sum(weights.values())
    return {c:w/total for c,w in weights.items()}


def model_logits(local, messages, labels):
    import mlx.core as mx

    tok = local.tokenizer
    ids = [tok.encode(letter, add_special_tokens=False) for letter in labels]
    if any(len(row)!=1 for row in ids):
        raise ValueError('当前模型的选项字母不是单个词元。')
    prompt = tok.apply_chat_template(messages, tokenize=True, continue_final_message=True, add_generation_prompt=False)
    if hasattr(prompt,'input_ids'):
        prompt = prompt.input_ids
    logits = local.model(mx.array([prompt]))[0,-1]
    return logits[mx.array([r[0] for r in ids])].astype(mx.float32).tolist()


def choose(local, messages, seed):
    parsed=options_in(messages)
    if not parsed:
        return local.sample_action(messages,seed)
    probs=distribution(messages,parsed,lambda prompt,labels:model_logits(local,prompt,labels))
    return random.Random(seed).choices(list(probs),weights=list(probs.values()))[0]
