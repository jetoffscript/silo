"""从单个居民自己的记录中提取模型上下文。原文始终留在通信簿与事件日志。"""
import re


def shorten(text, limit):
    if len(text) <= limit:
        return text
    marker = "〔中段省略〕"
    half = (limit - len(marker)) // 2
    return text[:half] + marker + text[-(limit - len(marker) - half) :]


def terms(text):
    # Chinese terms need not be separated by spaces. Adjacent characters also
    # let a specific object such as 蓝钥匙 find its earlier mention.
    parts = re.findall(r"[\u3400-\u9fff]+|[A-Za-z0-9_-]+", text.lower())
    return {pair for part in parts for pair in [part, *(part[i : i + 2] for i in range(len(part) - 1))]}


def select_indexes(texts, cue, budget, count):
    if len(texts) <= count and sum(map(len, texts)) <= budget:
        return range(len(texts))
    query = terms(shorten(cue, 512))

    def priority(i):
        return (i >= len(texts) - 3, len(terms(texts[i]) & query), i)

    used = 0
    selected = []
    for i in sorted(range(len(texts)), key=priority, reverse=True):
        if used + len(texts[i]) <= budget:
            selected.append(i)
            used += len(texts[i])
        if len(selected) == count:
            break
    return sorted(selected)


def recall(observations, cue):
    notes = [shorten(text, 600) for text in observations]
    return [notes[i] for i in select_indexes(notes, cue, 1800, 14)]


def correspondence(messages, cue):
    texts = [shorten(m["content"], 2000) for m in messages]
    return [
        {"role": messages[i]["role"], "content": texts[i]} for i in select_indexes(texts, cue, 4000, 16)
    ]
