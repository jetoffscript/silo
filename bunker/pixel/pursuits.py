"""A resident's personal work sample is made on a free break and shared only in person."""
import json
import re


from bunker.paths import ROOT
from bunker.simulation.world import ROSTER


PROFILES = json.loads((ROOT / "data" / "resident_pursuits.json").read_text(encoding='utf-8'))
# Each method has an aim and a visible, transferable technique. A work sample belongs to its maker.
METHODS = {
    '绘图': ('把{}画在一张随手能翻的图上', '在容易看反的边上多留一个记号'),
    '编结': ('给{}试一种耐用的结法', '把最容易松手的一步单独摊开画下来'),
    '量线': ('给{}做条对照刻线', '把第二次对过的位置紧挨着第一次标出来'),
    '留样': ('给{}留一张辨认用的样卡', '留出两格，把最容易看混的地方并在一起'),
    '编目': ('给{}理张查得快的索引', '在页边另留一道能翻到原处的记号'),
    '归类': ('给{}做一张分辨表', '先圈出两个相似样子之间最小的差别'),
}
SAMPLES = {'绘图': '手绘图', '编结': '试编绳样', '量线': '刻度条', '留样': '辨认卡', '编目': '索引页', '归类': '分辨表'}
DEMONSTRATIONS = {
    '绘图': '把两处参照点连在同一条线上',
    '编结': '留一个能解开的活扣，给人看清里面那道结',
    '量线': '在半格的位置多标一条短线',
    '留样': '把两份样子的边沿对齐，留出差别',
    '编目': '把最容易漏翻的一项折到页角',
    '归类': '并排挑出最容易弄混的两样，各加一道记号',
}


def technique(name):
    cfg = PROFILES[name]
    return DEMONSTRATIONS[cfg['做法']] if cfg['习惯'] == '互校' else METHODS[cfg['做法']][1]


def aim(name):
    cfg = PROFILES[name]
    return METHODS[cfg['做法']][0].format(cfg['对象'])


def initialize(name, person):
    cfg = PROFILES[name]
    if not person['priority']:
        person['priority'] = cfg['值班'] if '值班' in cfg else aim(name)
    if 'pursuit' in person:
        return
    progress = {'workplace': ROSTER[name]['地点']}
    for m in person['memory']:
        if m['tag'] == 'pattern_made':
            progress.update(made=m['source'], lastDay=m['day'])
        elif m['tag'] == 'pattern_wait':
            progress.update(waiting=m['source'], waitDay=m['day'], lastDay=m['day'])
        elif m['tag'] == 'pattern_sample':
            actor, target = m['participants']
            if actor == name:
                progress['shown'] = m['source']
            elif target == name:
                progress['sample'] = {
                    'source': m['source'],
                    'maker': actor,
                    'technique': m['text'].partition('这里我')[2].rstrip('。'),
                }
        elif m['tag'] == 'pattern_feedback':
            progress['feedback'] = {'source': m['source'], 'maker': m['participants'][0], 'day': m['day']}
        elif m['tag'] in ('pattern_used', 'pattern_checked', 'pattern_reviewed'):
            progress.update(revised=m['source'], lastDay=m['day'])
    person['pursuit'] = progress


def asks_about_own_sample(name, text):
    if not re.search(r'进度|做好|做完|做到|画好|画完|画到|弄好|怎么样|做得|画得|谁.*用', text):
        return False
    if any(other != name and other in text for other in ROSTER):
        return False
    cfg = PROFILES[name]
    medium = SAMPLES[cfg['做法']]
    # Match a recognizable fragment of the subject as well as the medium.
    # "图画好了吗" alone cannot identify which drawing the writer means.
    stems = (cfg['对象'][i:i + 2] for i in range(len(cfg['对象']) - 1))
    return (medium in text or cfg['做法'] == '绘图' and '图' in text) and any(stem in text for stem in stems)


def answer(name, person, text=''):
    card = person['pursuit']
    intro = f'我想{aim(name)}。'
    if re.search(r'回信|谁.*用|有人用|后来.*用', text) and (card.get('feedback') or card.get('shown')):
        if card.get('feedback'):
            ref = card['feedback']
            message = next(m for m in person['memory'] if m['source'] == ref['source'])
            return '我收到过试用人的回信。' + message['text'], ref['source']
        note = next(m for m in person['memory'] if m['source'] == card['shown'])
        return f"第{note['day']}天给{note['participants'][1]}看过，之后我还没收到试用回信。", note['source']
    if card.get('tableTrial'):
        trial = card['tableTrial']
        source = trial.get('used') or trial['source']
        note = next(m for m in reversed(person['memory']) if m['source'] == source)
        return f"第{note['day']}天，{note['text']}", source
    for key in ('revised', 'shown', 'made'):
        if key in card:
            note = next(m for m in reversed(person['memory']) if m['source'] == card[key])
            return f"第{note['day']}天，{note['text']}", note['source']
    if card.get('sample'):
        who = card['sample']['maker']
        return f'{intro}我看过{who}自己的样卡。下次在本岗有空，我想试试那张卡上的办法。', card['sample']['source']
    if card.get('waiting'):
        return f'{intro}上回我圈出了想问的那一处。下次再遇不上示范，我会自己先试一遍。', card['waiting']
    habit = PROFILES[name]['习惯']
    next_step = {
        '看样': '我想先看看同事做过的样卡，再起自己的第一张。',
        '互校': '等午休手头有空，我想先做一张，再找人帮我挑错。',
        '自验': '我想趁留在本岗吃午饭时做一张，隔一班自己重新试过。',
    }[habit]
    return ('我还没做出第一份。' if asks_about_own_sample(name, text) else '') + intro + next_step, None


def home_break(game, name, period='午休', break_source=None):
    p = game.people[name]
    card = p['pursuit']
    if (
        p['energy'] < 40
        or p['debt'] > 1
        or p['place'] != card['workplace']
        or card.get('lastDay') == game.day
    ):
        return
    cfg = PROFILES[name]
    trial = card.get('tableTrial')
    if trial and not trial.get('used') and trial['day'] < game.day:
        p['activity'] = f"{period}在自己的{SAMPLES[cfg['做法']]}上试晚桌带回来的办法"
        text = f"我在关于{cfg['对象']}的{SAMPLES[cfg['做法']]}上照{trial['maker']}演示的那样，{trial['technique']}，又拿原样对了一遍。"
        used = game._action(name,text,'table_trial_used')
        used.update(tableAction='use_sample',because=trial['source'])
        if break_source:
            used['breakSource'] = break_source
        game._letter(name,trial['maker'],f"我在{p['place']}拿自己的{SAMPLES[cfg['做法']]}试过了。"
                     f"你教我的一步是{trial['technique']}，我用来核对{cfg['对象']}。",'table_trial_reply',because=used['id'])
        trial['used'] = used['id']
        card['lastDay'] = game.day
        return
    if card.get('revised'):
        return
    sample = card.get('sample')
    # A listener who prefers a model waits for an actual encounter. A private draft needs no audience.
    if cfg['习惯'] == '看样' and not sample and not card.get('waiting'):
        e = game._action(name, f"{period}先把{cfg['对象']}最拿不准的一处圈出来，想见过同事的小样再动手。", 'pattern_wait')
        e.update(socialAction='waited_for_pattern')
        if break_source:
            e['breakSource'] = break_source
        card.update(waiting=e['id'], waitDay=game.day, lastDay=game.day)
        return
    if cfg['习惯'] == '看样' and not sample and card.get('waitDay') == game.day:
        return
    method = technique(name)
    if not card.get('made'):
        item = SAMPLES[cfg['做法']]
        p['activity'] = f"{period}，整理关于{cfg['对象']}的{item}"
        lead = '上回想找人示范，还没看到。我先试了一遍。' if card.get('waiting') and not sample else ''
        e = game._action(name, f"{lead}{period}时我{aim(name)}。我{method}。", 'pattern_made')
        card.update(made=e['id'], lastDay=game.day)
        e.update(socialAction='made_pattern', technique=method)
        if break_source:
            e['breakSource'] = break_source
        if sample:
            e['because'] = sample['source']
        elif card.get('waiting'):
            e['because'] = card['waiting']
        return
    if sample:
        who = sample['maker']
        borrowed = sample.get('technique')
        if not borrowed:
            original = next(e for e in game.data['log'] if e['id'] == sample['source'])
            borrowed = original['text'].partition('这里我')[2].rstrip('。')
        if not borrowed or borrowed == method:
            return
        e = game._action(name, f"改了自己关于{cfg['对象']}的小样。我照{who}演示的办法，{borrowed}。", 'pattern_used')
        e.update(socialAction='used_pattern', because=sample['source'])
        feedback = game._letter(
            name, who, f"我今天在{p['place']}照你教的办法改了{cfg['对象']}的{SAMPLES[cfg['做法']]}。我自己试过了。", 'pattern_feedback'
        )
        feedback['because'] = e['id']
        game.people[who]['pursuit']['feedback'] = {'source': feedback['id'], 'maker': name, 'day': game.day}
    elif card.get('feedback') and card['feedback']['day'] < game.day:
        ref = card['feedback']
        e = game._action(
            name, f"摊开关于{cfg['对象']}的{SAMPLES[cfg['做法']]}，把{ref['maker']}回信中实际试过的用途添在边上。", 'pattern_reviewed'
        )
        e.update(socialAction='reviewed_pattern', because=ref['source'])
    elif cfg['习惯'] == '自验':
        e = game._action(name, f"盖住前一张的小字，自己把{cfg['对象']}重做一遍，再拿原样逐处核对。", 'pattern_checked')
        e.update(socialAction='checked_pattern', because=card['made'])
    else:
        return
    card['revised'] = e['id']
    card['lastDay'] = game.day
    if break_source:
        e['breakSource'] = break_source
    p['activity'] = f"{period}，复查关于{cfg['对象']}的{SAMPLES[cfg['做法']]}"


def share_at_board(game, group):
    room = game.people[group[0]]['place']
    busy = {
        n
        for e in reversed(game.data['log'])
        if e['day'] == game.day and e['time'] == '12:00' and e['kind'] == 'talk' and e.get('place') == room
        for n in (e['from'], e['to'])
    }
    for maker in group:
        p = game.people[maker]
        card = p['pursuit']
        cfg = PROFILES[maker]
        if (
            maker in busy
            or cfg['习惯'] != '互校'
            or not card.get('made')
            or card.get('shown')
            or p['energy'] < 40
        ):
            continue
        candidates = []
        for name in group:
            q = game.people[name]
            if (
                name == maker
                or name in busy
                or q['pursuit'].get('sample')
                or q['pursuit'].get('revised')
                or q['pursuit'].get('tableTrial') and not q['pursuit']['tableTrial'].get('used')
                or q['energy'] < 40
                or q['debt'] > 1
            ):
                continue
            if technique(name) == technique(maker):
                continue
            known = name in p['trust'] or name in p['contacts']
            shared_method = PROFILES[name]['做法'] == cfg['做法']
            if known or shared_method:
                candidates.append(
                    (PROFILES[name]['习惯'] == '看样', shared_method, p['trust'].get(name, 48), name)
                )
        if not candidates:
            continue
        recipient = max(candidates)[-1]
        method = technique(maker)
        e = game._talk(
            maker, recipient, f"这是我做的{SAMPLES[cfg['做法']]}，记的是{cfg['对象']}。你看，这里我{method}。", 'pattern_sample'
        )
        e.update(socialAction='showed_pattern', because=card['made'], technique=method)
        card['shown'] = e['id']
        game.people[recipient]['pursuit']['sample'] = {'source': e['id'], 'maker': maker, 'technique': method}
        busy.update((maker, recipient))


def before_work(game, name):
    p = game.people[name]
    prior = next(
        (m for m in reversed(p['memory']) if m['day'] == game.day - 1 and m['tag'] in ('worked', 'training')),
        None,
    )
    if prior:
        home_break(game, name, '开班前', prior['source'])
