"""Named invitations a resident actually read; a destination is not an attendance sheet."""
import json
import re

from bunker.agents.inference import action_text, split_priority
from bunker.pixel.society import WISHES

PLACES = tuple(wish[1] for wish in WISHES.values())
QUOTES = re.compile(r'“[^”]*”|「[^」]*」|『[^』]*』|"[^"]*"')


def addressees(text, home, roster):
    rows = []
    for clause in re.split(r'[。；;！？!?\n]', QUOTES.sub('', text)):
        clause = clause.strip(' ，,：:')
        if not clause or re.search(r'听说|据说|有人问|如果|假如|不要|不用|不必|别去|无需', clause):
            continue
        match = re.fullmatch(r'(?:这场|本桌|今晚|这次)?(只请|邀请|请)(.+?)(?:两位|几位)?(?:先|直接|一起)?(?:来|去|到)(.*)', clause)
        exclusive = bool(match and match[1] == '只请')
        if match:
            names, tail = match[2], match[3]
        else:
            match = re.fullmatch(r'(.+?)[，,]?请(?:先|直接|一起)?(?:来|去|到)(.*)', clause)
            if not match:
                continue
            names, tail = match.groups()
        asked = set(re.split(r'\s*(?:、|和|跟|与|以及|及|，|,)\s*', names.strip()))
        if not asked or not asked.issubset(roster):
            continue
        place = next((p for p in PLACES if tail.startswith((p,p[2:]))), None)
        if place is None:
            if tail and not tail.startswith(('核实','碰头','核对','商量','讨论','报到','签字','看看')):
                continue
            place = home
        rows.append((asked, place, exclusive))
    return rows


def read(game, name, known):
    requests = {}
    for table, notes in known:
        for note in notes:
            original = game.data['log'][int(note['source'][1:])-1]
            if note['tag'] == 'notice_relay':
                told = re.search(r'转述过：“(.+)”。', note['text'])
                words = told[1] if told else ''
            else:
                words = original['text']
            for names, place, exclusive in addressees(words, table['place'], game.people):
                direct = name in names
                if not direct and not exclusive:
                    continue
                trust = game.people[name]['trust'].get(original['from'],48)
                evidence = dict(source=note['source'], named=direct, exclusive=exclusive, trust=trust)
                # The same words forwarded twice count as one invitation.
                if place not in requests or direct and not requests[place]['named']:
                    requests[place] = evidence
    return requests


def choose(game, name, options, requests):
    legal = {f"去{table['place']}": table['place'] for score,table,*_ in options if score is not None}
    willing = [(score,table['place']) for score,table,*_ in options if score is not None and score >= 0]
    winner = max(willing,key=lambda row:(row[0],game._roll(name, '同晚两桌'+row[1],hour=19)))[1] if willing else None
    if not legal or not any(row['named'] for row in requests.values()) or not game.decider:
        return winner, '本人判断'
    legal['留在原处'] = None
    inputs = dict(本人=name, 侧重=game.people[name]['priority'],
                  出发前的打算=[dict(地点=t['place'],当时依据=reason) for _,t,_,_,reason in options],
                  可选行动=list(legal))
    messages = [dict(role='system',content='你是收到碰头邀请的居民。按照自己的事情和实际收到的邀请，决定今晚去哪里。市长点名也可以拒绝。只输出一个可选行动。'),
                dict(role='user',content=json.dumps(inputs,ensure_ascii=False))]
    try:
        raw = game.decider(messages,game._roll(name,'下班去哪桌',hour=19))
        choice = action_text(split_priority(raw)[0]) if isinstance(raw,str) else None
        if choice in legal:
            return legal[choice], game.model_label
    except Exception:
        pass
    return winner, '本人判断'
