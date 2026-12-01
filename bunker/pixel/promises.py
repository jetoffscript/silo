"""Recognize personally verifiable municipal commitments to a specific shift."""
import re


DATE = re.compile(r'今天|今日|今晚|明天|明日|明晚|第(\d{1,2})天')
REST = re.compile(r'补休|轮休|还休')
RETURN = re.compile(r'归建|回原岗|归原岗|恢复原班')
REPORTED = re.compile(r'如果|假如|要是|若能|万一|听说|据说|听到|想知道|打听|想补休|想轮休|想归建|希望|'
                      r'也许|可能|能否|可否|是否|有没有|是不是|查一下|查查|查过|核实|核对|记录|提过|申请|'
                      r'不|取消|推迟|暂停|暂缓|没有|请转告|请告诉|[：:「“『"？?]|(?:说|问)(?:过|起|了)?')


def commitments(text, today, names, recipient=None, term_days=10):
    found = []
    # Preserve punctuation which changes an assertion into a question.
    for sentence in re.findall(r'[^。！？!?；;\n]+[。！？!?；;]?', text):
        if REPORTED.search(sentence):
            continue
        context = ''
        for clause in re.split(r'[，,]', sentence):
            kinds = [kind for kind, pattern in (('rest', REST), ('return', RETURN)) if pattern.search(clause)]
            if not kinds:
                context = clause
                continue
            if len(kinds) != 1:
                context = ''
                continue
            when = DATE.search(clause) or DATE.search(context)
            if when:
                due = int(when[1]) if when[1] else today + int(when[0].startswith('明'))
                subjects = [n for n in names if n in clause] or [n for n in names if n in context]
                if not subjects and recipient and '你' in context + clause:
                    subjects = [recipient]
                if today <= due <= term_days:
                    for n in subjects:
                        promise = (n, due, kinds[0])
                        if promise not in found:
                            found.append(promise)
            context = ''
    return found
