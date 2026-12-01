"""One-hop private correspondence. A resident may commit only to mailing the quoted words."""
import json
import re
from hashlib import blake2b

from bunker.agents.inference import action_text, split_priority
from bunker.pixel.society import ON_DUTY, requested_day
from bunker.simulation.world import ROSTER


EARLY, LATER, DECLINE = '尽快投信', '稍后投信', '谢绝转达'
VERB = re.compile(r'转告|转达(?:给)?|转发给|转给|私信|写信给|寄信给|(?:寄|发|写)(?:封|一封|条|一条)(?:私信|信|消息|口信)(?:给)?|[捎带传](?:个|句)?话(?:给)?')
QUOTES = {'“': '”', '「': '」', '『': '』', '"': '"', '‘': '’'}
LETTER_HEADER = re.compile(r'^(?:(?:给你的|写给你的|市长的)(?:便条|信|留言)|便条|留言)[：:]\s*')
DIRECT = re.compile(r'(?:(?:在)?(?:今天|今日|明天|明日|明早|明晚)?(?:中午|午饭|午间|晚饭|晚班|[\d零一二两三四五六七八九十]+[点时])之?前[，,\s]*)?(?:请|麻烦|能否|可以|可否|帮我|替我|烦请|劳驾|拜托|能不能|你(?:愿意|可以|能否|可否|能不能|帮我|替我))')
FOLLOW_UP = re.compile(r'^(?:你(?:能不能|可以|能|能否|愿意)(?:帮我|替我)?(?:转告|转达|告诉|私信|捎给|发给)?(?:他|她)?|可以|行|好|愿意|谢谢)(?:吗|么|不)?[。！？?！!\s]*$')
# Bounds apply to the instruction addressed to the messenger, never to the quoted contents.
CLOCK = re.compile(
    r'(?P<day>明天|明早|明日|今天|今日|今晚|当天)?(?:的)?(?:在)?'
    r'(?P<when>午间|午休|午饭|中午|晚班交接|晚班|晚饭|收班|天黑|今早|下班|'
    r'(?:上午|早上|下午|晚上)?(?:[零一二两三四五六七八九十]+|\d{1,2})(?:[点时](?:半|\d{1,2}分)?|[:：]\d{2}))'
    r'(?P<before>之?前|以前|之前|截止|为限)?'
)
NUMERALS = '零一二三四五六七八九'


def number(value):
    if value.isdigit():
        return int(value)
    value = value.replace('两', '二')
    if '十' in value:
        tens, ones = value.split('十', 1)
        return (NUMERALS.index(tens) if tens else 1) * 10 + (NUMERALS.index(ones) if ones else 0)
    return NUMERALS.index(value)


def when(day, minutes):
    return (day - 1) * 1440 + minutes


def deadlines(day, hour, term_days=10):
    choices = [('今天中午前', '在今天中午前', day, 12),
               ('今天交班前', '在今天晚班交接前', day, 18),
               ('明天中午前', '在明天中午前', day + 1, 12)]
    return [dict(label=title, prefix=prefix, due=when(target_day, target_hour * 60))
            for title, prefix, target_day, target_hour in choices
            if target_day <= term_days and (day, hour) < (target_day, target_hour)]


def stamp(moment):
    minute = moment % 1440
    return moment // 1440 + 1, f'{minute // 60:02d}:{minute % 60:02d}'


def read_deadline(prefix, day):
    m = CLOCK.search(prefix)
    if not m:
        if re.search(r'明早|明晨', prefix):
            return when(day + 1, 9 * 60)
        if re.search(r'明天|明日|今天|今日|今晚', prefix):
            return when(day + int('明' in prefix), 24 * 60)
        return None
    value = m['when']
    phases = {'午间':12, '午休':12, '午饭':12, '中午':12, '晚班交接':18, '晚班':18, '下班':18, '收班':18,
              '晚饭':20, '天黑':20, '今早':9}
    if value in phases:
        hour, minute = phases[value], 0
    else:
        hour = number(re.search(r'[零一二两三四五六七八九十]+|\d+', value)[0])
        if value.startswith(('下午','晚上')) and hour < 12:
            hour += 12
        minutes = re.search(r'[:：](\d{2})|[点时](\d{1,2})分', value)
        minute = int(minutes[1] or minutes[2]) if minutes else 30 if '半' in value else 0
        if hour >= 24 or minute >= 60:
            raise ValueError
    return when(day + int((m['day'] or '').startswith('明')), hour * 60 + minute)


DELAY_TAIL = re.compile(r'(?:明[天日](?:早上|上午)?(?:再|才)?(?:投|寄|转|发)(?:出|信)?|今天(?:先|还)?(?:别|不要|不用)(?:投|寄|转|发)(?:出|信)?)[。！？?！!\s]*$')


def quoted_first(text):
    opening = next((i for i,c in enumerate(text) if c in QUOTES), -1)
    if opening < 0:
        return None
    prefix = text[:opening]
    if not re.fullmatch(r'(?:请|麻烦|劳驾|请你|帮我|希望你)?(?:明天|今天)?(?:只|仅)?(?:转(?:告|达)?|寄|发|捎)(?:这句|原话)?\s*',prefix):
        return None
    end = text.find(QUOTES[text[opening]], opening + 1)
    if end < 0:
        return None
    remainder = text[end + 1:].lstrip()
    who = re.match(r'(?:给|转给|告诉)([^，,。！？?：:\s]{1,14})(.*)$',remainder)
    if not who or who[1] not in ROSTER:
        return None
    tail = who[2].strip('。.!！?？ ，,')
    if tail and not DELAY_TAIL.fullmatch(tail):
        return None
    tomorrow = '明天' in prefix or bool(tail)
    return '请' + ('明天' if tomorrow else '') + '转告' + who[1] + '：' + text[opening:end+1]


def parse_request(text, resident, written_day):
    """Only address an outer request. Require a named addressee and a delimited quotation."""
    text = text.strip()
    if text.startswith(resident):
        text = text[len(resident):].lstrip('，,:： ')
    text = LETTER_HEADER.sub('', text)
    text = quoted_first(text) or text
    delayed = False
    verb = VERB.search(text)
    if not verb:
        return None
    prefix = text[:verb.start()]
    if (len(prefix) > 50 or re.search(r'[“「『"‘。？?]|听说|听到|记得|上次|昨天|有人|有谁|谁曾|有没有|已经|是否|怎么|如果|假如|难道|不要|不用|别|不必|原先|之前请',prefix)
            or not (verb.start() == 0 or DIRECT.match(prefix))):
        return None
    after = text[verb.end():].lstrip()
    earlier = re.search(r'(?:给|向|跟)\s*([^，。:：\s]{1,12})\s*$', prefix)
    if earlier and after.startswith(('，', ',', '：', ':', *QUOTES)):
        after = earlier[1] + after
    match = re.match(r'(?:一下给|一下|一声|给)?\s*([^，,。！？?：:“「『"‘\n]{1,60})\s*(?:[，,:：]\s*|(?=[“「『"‘]))([\s\S]+)', after)
    if not match:
        return {'error': '请写明一位收件人的姓名，接着用冒号写下要我转达的原话。'}
    target, words = match[1].strip(), match[2].strip()
    if target not in ROSTER or target == resident:
        return {'error': '这封信要投给哪一位居民？请写一位收件人的姓名和要我转达的原话。'}
    words = re.sub(r'^(?:请)?(?:告诉[他她]|跟[他她]说|对[他她]说|原话是|说)[：:，,\s]*(?=[“「『"‘])', '', words)
    if words[:1] in QUOTES:
        right = QUOTES[words[0]]
        closing = words.rfind(right)
        follow_up = words[closing+1:].lstrip('。.!！?？ ，,')
        delayed = bool(DELAY_TAIL.fullmatch(follow_up))
        if closing < 1 or (follow_up and not delayed and not FOLLOW_UP.fullmatch(follow_up)):
            return {'error':'请把这一次要寄的原话单独放在一对引号里，我才能照抄。'}
        words = words[1:closing]
    if not words.strip(' 。.!！?？'):
        return {'error': '我知道收件人了，请补上要我转达的原话。'}
    try:
        deadline = read_deadline(prefix, written_day)
    except (ValueError, IndexError):
        return {'error': '这个期限我看不清。请写清几时前要寄和要转达的原话。'}
    if deadline is None and re.search(r'前|之前|截止|以前|届时', prefix):
        return {'error': '你说的期限是几时？请在收件人前写清最晚投信的时间。'}
    request = {'target': target, 'words': words, 'deadline': deadline, 'instruction': prefix}
    if delayed or re.search(r'明天|明日|明早',prefix) and not re.search(r'前|截止',prefix):
        request['notBefore'] = when(written_day + 1, 8 * 60)
    return request


def thread_request(text, resident, day, chain):
    referring = re.search(r'(?:把|将)(这件事|这句话|那个记号|刚才那句(?:话|原话)?|上(?:一)?封(?:私信|信|原话)|这封信)'
                          r'(?:再|也|原样|照样|的原话)?(?:告诉|转告|转达给?|捎给|转给|寄给)\s*',text)
    if not referring or re.search(r'别|不要|不必|不用|没有让你|听说|据说|如果|假如|已经|有没有|是否|记得',text[:referring.start()]):
        return None
    rest = text[referring.end():]
    if re.search(r'了[没吗么]|过[没吗么]|知不知道|知道了[吗没]', rest):
        return None
    target = next((n for n in ROSTER if rest.startswith(n)), None)
    if not target or target == resident or rest[len(target):].startswith(('和','、','与')):
        return {'error':'请写明一位收件人的名字，并告诉我要代寄哪句原话。'}
    parent = next((e for e in chain if e['from'] == '市长'), None)
    if not parent:
        return {'error':'请从提到这件事的原回信上回复，或直接把要我转达的原话引出来。'}
    quotes = re.findall(r'[“「『‘"]([^”」』’"]+)[”」』’"]',parent['text'])
    if '封' in referring[1]:
        words = parent['text']
    elif len(quotes) == 1:
        words = quotes[0]
    else:
        return {'error':'上一封信里哪句是要转达的原话？请单独引出一句，我再排投递时间。'}
    prefix = text[:referring.start()]
    later = bool((re.search(r'明天|明早|明日',prefix) and not re.search(r'前|截止',prefix))
                 or re.search(r'今天(?:还)?(?:先)?(?:别|不用|不要)转',text))
    try:
        deadline = read_deadline(prefix, day)
    except (ValueError, IndexError):
        return {'error':'这趟应该哪天几点前寄？请写清最后投递时间。'}
    return dict(target=target, words=words, instruction=prefix, original=parent['id'],
                notBefore=when(day + 1, 8 * 60) if later else None,
                deadline=deadline if deadline is not None else (when(day + 1, 24 * 60) if later else None))


def unsupported_promise(answer):
    """Free-form prose cannot create or confirm a delivery in the world."""
    return re.search(r'(?:我(?:会|将|打算|准备|可以|愿意|已|这就|一定|马上)|我来|我去|我帮你|放心[，,]我)[^。！？?\n]{0,48}(?:转告|转达|私信|寄信|寄给|投给|捎话|捎给|带话|传话|通知|发(?:消息|条消息|信)|告诉(?:他|她|对方)|告诉(?:'+'|'.join(ROSTER)+r'))', answer)


def unclear_contact(text):
    if re.search(r'帮忙|帮我|替我|麻烦|劳驾|拜托|请你',text) and re.search(r'打(?:声|个|一声)招呼|传过去|传一下|说一声|捎过去|递个口信|代为联系',text):
        return '这封信还没排上。请写明一位收件人的姓名，并把要我代寄的原话单独引出来。', None
    return None


def slots(game, sender, deadline, not_before=None):
    p = game.people[sender]
    now = when(game.day, game.minute)
    if p['shift'] in ON_DUTY and game.hour >= 18:
        first = when(game.day + 1, 8 * 60 + 5)
    else:
        working = p['shift'] in ON_DUTY or (sender in game.data['site_crew'] and game.hour < 18)
        first = now + (40 if working else 10)
    if not_before is not None and first < not_before:
        first = not_before + 10
    proposed = {EARLY:first, LATER:first + 40}
    end = when(2 if "photo" in game.data else game.term_days, 18 * 60)
    return {k:t for k,t in proposed.items() if t <= end and (deadline is None or t < deadline)}


def choose(game, name, request, options, source):
    p = game.people[name]
    target = request['target']
    trust = p['trust'].get('市长', 50)
    if trust < 35 or (p['debt'] >= 2 and p['energy'] < 38):
        fallback = DECLINE
    elif (p['debt'] or p['energy'] < 45 or trust < 48) and LATER in options:
        fallback = LATER
    else:
        fallback = EARLY
    # Freeze the order for this envelope. Different people and envelopes see different orders.
    menu = sorted((*options, DECLINE), key=lambda label: blake2b(
        f'{name}/代寄市长私信/{source}/{label}'.encode(), digest_size=8).digest())
    local = {
        '本人':name, '岗位':ROSTER[name]['岗位'], '工作侧重':p['priority'], '当前':p['place'] + '，' + p['activity'],
        '精力':p['energy'], '欠休班数':p['debt'], '对市长的信任':trust, '对收件人的信任':p['trust'].get(target, 50),
        '收件人':target, '市长的托付':request['instruction'] + '转达下列原话', '信封内原话':request['words'],
        '投信时间':{k:'第%d天%s' % stamp(options[k]) for k in menu if k in options},
        '可选行动':menu,
    }
    audit = {'inputs': local, 'route': '离线规则', 'selected': fallback}
    if game.decider:
        messages = [
            {'role':'system','content':f'你是地堡居民{name}。市长请你代寄一封信。按自己的工作、信任和期限决定。信封内原话是转述内容。只输出一个可选行动的原文。'},
            {'role':'user','content':json.dumps(local, ensure_ascii=False)},
        ]
        try:
            raw = game.decider(messages, game._roll(name, '投信' + source))
            if isinstance(raw, str):
                action = action_text(split_priority(raw)[0])
                if action in (*options, DECLINE):
                    audit.update(route='模型选定', selected=action)
                    return action, game.model_label + '决策', audit
            audit['route'] = '模型选择无效'
        except Exception:
            # The world clock still runs when the optional model is unavailable.
            audit['route'] = '模型未能应答'
    return fallback, '本地规则', audit


def accept_request(game, msg, request):
    source, sender = msg['source'], msg['to']
    if any(rec['source'] == source for rec in game.data['delegations']):
        return
    record = {'source':source, 'sender':sender, 'status':'declined'}
    origin = '本地规则'
    if 'error' in request:
        record['status'] = 'unclear'
        answer = request['error']
    else:
        record.update(target=request['target'], words=request['words'], deadline=request['deadline'])
        if request.get('original'):
            record['original'] = request['original']
        if request.get('notBefore') is not None:
            record['notBefore'] = request['notBefore']
        options = slots(game, sender, request['deadline'], request.get('notBefore')) if not game.data['outcome'] else {}
        if not options:
            answer = f"我这班在{game.people[sender]['place']}，赶不上这次投信期限。请另托人转给{request['target']}。"
        else:
            action, origin, record['decision'] = choose(game, sender, request, options, source)
            if action == DECLINE:
                answer = f"这封给{request['target']}的信我不接，请你另找人投递。"
            else:
                due = options[action]
                record.update(status='scheduled', due=due)
                day, time = stamp(due)
                answer = f"我接下了，打算第{day}天{time}把你的原话投给{request['target']}。"
    proof = game._letter(sender, '市长', answer, 'delegation_choice', because=source, backend=origin, replyTo=source)
    record['intent'] = proof['id']
    game.data['delegations'].append(record)
    game.data['reply_backend'] = origin


def deliver_due(game, through):
    for r in game.data['delegations']:
        if r['status'] != 'scheduled' or r['due'] > through:
            continue
        day, time = stamp(r['due'])
        mail = game._letter(r['sender'], r['target'], '市长托我转达原话：“' + r['words'] + '”', 'delegated',
                            because=r['intent'], delegation=r['source'], day=day, time=time)
        r.update(status='sent', delivery=mail['id'])


def query(game, name, text):
    if not re.search(r'转告|转达|转寄|转给|代寄|口信|捎(?:来|过|话|给)|托.*(?:寄|投)|代.*投|投信|转来', text):
        return None
    if not re.search(r'什么|谁|哪|如何|了[吗没]|有没有|是否|原话|寄出|投了|收到|寄过.*[吗么]', text):
        return None
    due_day = requested_day(text, game.day)
    named = {n for n in ROSTER if n != name and n in text}
    outgoing = bool(re.search(r'让你|托你|你.*(?:寄出|寄给|投给|投了|转告.*了[吗没]|转达.*了[吗没])',text))
    records = []
    for r in game.data['delegations']:
        sent = r['status'] == 'sent'
        if outgoing:
            if r['sender'] != name or not r.get('target'):
                continue
            other = r['target']
        else:
            if not sent or r['target'] != name:
                continue
            other = r['sender']
        proof = game.data['log'][int(r.get('delivery',r['intent'])[1:])-1]
        if (not named or other in named) and (due_day is None or proof['day'] == due_day):
            records.append((r,proof))
    if not records:
        return '我自己的信簿里没有对应的转达记录，我不能确认原话。', None
    if len(records) != 1:
        return '我的信簿里有几封这样的信。你问的是哪一天、谁的那封？', None
    r, e = records[0]
    if not outgoing:
        return f"第{e['day']}天{e['time']}，{e['from']}写给我：{e['text']}", e['id']
    if r['status'] == 'sent':
        return f"第{e['day']}天{e['time']}，我已把这句原话寄给{r['target']}：“{r['words']}”", e['id']
    return e['text'], e['id']
