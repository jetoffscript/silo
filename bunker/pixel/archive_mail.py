"""Interpret instructions separately from questions about a resident's own experience."""
import re


def is_question(text):
    question = re.sub(r'谁(?:来|想|要)?借.{0,4}(都|也)', '', text)
    question = re.sub(r'谁[也都](?=别|不)', '', question)
    return bool(re.search(r'[?？]|是否|有没有|怎么|为什么|谁|在哪|哪里|去向|了没有|[吗么][。！! ]*$', question))


def direct_request(text):
    words = re.sub(r'“[^”]*”|「[^」]*」|『[^』]*』|"[^"]*"|‘[^’]*’', '', text)
    if re.search(r'如果|假如|假设|是不是让|据说|听说|有人说|只是想问|不是让|没让|没(?:有)?说过|说你(?:准|允|同意)', words):
        return ''
    if is_question(words):
        polite = re.match(r'(?:你)?(?:能不能|能否|可不可以|可以请|能请|麻烦你)', words)
        if not polite or not re.search(r'送回|归还|取回|上楼看|到.{0,3}档案室(?:看|辨认|核对)', words):
            return ''
    return words


def policy_in(text):
    text = direct_request(text)
    if not text:
        return None
    # An invitation upstairs is compatible with keeping the original in the cabinet.
    for clause in re.split(r'[，,。；;！!]', text):
        if (re.search(r'请|让|叫|邀请', clause) and not re.search(r'别|不要|不用|不许|不准', clause)
                and re.search(r'上楼|来档案室|在档案室看|到.{0,3}档案室(?:看|核对|辨认)', clause)):
            return 'invite'
    custody = r'外借|借出|带[去到出离走]|拿[去出走]|送去|出档案室'
    forbid = r'别|不要|不能|不可(?:以)?|不许|不准(?:许)?|不同意|不允许|禁止|暂不'
    if (re.search(f'(?:{forbid})[^，。；]{{0,14}}(?:{custody})', text)
            or re.search(r'别借|不外借|留柜|留在.{0,8}(柜|档案室)|先问我|征求我的同意|只准在档案室|原件锁好', text)):
        return 'hold'
    for clause in re.split(r'[，,。；;！!]', text):
        carried = re.search(r'把(.{1,18}?)(?:带去|带到|带出|送去|借出)', clause)
        if carried and not re.search(r'照片|原件|相片|合影|它|这张', carried[1]):
            continue
        if (re.search(r'(?:准许|允许|批准|同意|可以|准予).{0,16}(?:外借|借出|借给|带[去到出走下]|带.{0,5}下楼)', clause)
                or re.search(r'带(?:着原件到中层|去)食堂', clause)):
            return 'permit'
    return None


def answer_to_permission(text):
    answer = text.strip(' 。！!')
    if answer in ('可以', '同意', '准了', '好', '没问题'):
        return 'permit'
    if answer in ('不行', '不可以', '不同意', '别去', '不准'):
        return 'hold'
    return None


def latest_loan_record(game, custodian):
    for e in reversed(game.data['log']):
        if e['from'] == custodian and (e.get('archiveAct') == 'pickup' or e.get('cabinetCount') == 'present'):
            return e
        if e['to'] == custodian and e.get('archiveAct') == 'returned':
            return e
    return None


def testimony(game, c, name, text, source):
    if name == c['owner'] and re.search(r'公开|张贴|公告栏', text) and re.search(r'同意|授权|答应|允许', text):
        return '我交给档案室是为了辨认照片里的人。那封寄存信只托人看原件，并没有授权公开张贴。', c['source']
    own = [e for e in game.data['log'] if e.get('archiveAct') and name in (e['from'], e['to'])
           and e['id'] != source and '市长' not in (e['from'], e['to'])]
    physical = [e for e in own if e['archiveAct'] in ('view','pickup','return')]
    if re.search(r'来历|谁家|谁的(?:照片|合影)|哪(?:儿|里)来的|为什么.{0,10}(?:寄存|交给档案室)|谁(?:来)?寄存', text):
        if name == c['owner']:
            return f'是我家的合影。我托档案室收好原件，想请旧邻居{c["reader"]}辨认照片上的人。', c['source']
        if name == c['keeper']:
            return f'{c["owner"]}寄存时写信说是家里的合影，想找人辨认。照片以前的经历我得问物主。', c['source']
        appointment = next((e for e in own if e['archiveAct'] == 'appointment' and e['to'] == name), None)
        if appointment:
            return f'{appointment["from"]}写信约我辨认，说是家里的合影。', appointment['id']
        return '我没经手最初的寄存，照片是哪家留下的我没法确认。', source
    if re.search(r'知不知道|知道|听说过|听过|收到过', text) and re.search(r'不准|禁止|指令|命令|留柜|不许|外借', text):
        earliest = next((e for e in physical if e['archiveAct'] == 'pickup'), None)
        cutoff = int(earliest['id'][1:]) if earliest and re.search(r'当时|(?:取|拿|领).{0,5}(?:时|之前)', text) else int(source[1:])
        for e in reversed(game.data['log'][:cutoff - 1]):
            if e.get('archiveAct') == 'read' and e['from'] == name and policy_in(game.data['log'][int(e['because'][1:])-1]['text']):
                return '我亲自读过这条：' + e['text'], e['id']
            if e.get('archiveAct') == 'read_mail' and e['from'] == name:
                document = game.data['log'][int(e['because'][1:])-1]
                return '我收到过市长的原话：“' + document['text'] + '”', document['id']
            if (e.get('archiveAct') in ('instruction','question') and e['to'] == name
                    and e['id'] not in c.get('mailRead', {}) and policy_in(e['text'])):
                return '我收到过市长的原话：“' + e['text'] + '”', e['id']
            if e.get('archiveAct') == 'relay' and e['to'] == name:
                return f'{e["from"]}给我转过口信：“{e["text"]}”', e['id']
        return '那时我没有收到市长给我的保管指令，也没亲眼读到相关通告。', source
    if re.search(r'谁.{0,5}(?:让|托|叫|请|拜托|委托|告诉|转告|转达)|(?:谁|哪位).{0,4}(?:给你|写信)|谁先找', text):
        requests = [e for e in own if e['to'] == name and e['archiveAct'] in
                    ('errand', 'invite', 'appointment', 'deposit', 'relay', 'recall')]
        if requests:
            e = requests[0] if re.search(r'最早|最先|谁先|一开始', text) else requests[-1]
            return f'{e["from"]}给我写过：“{e["text"]}”', e['id']
    if re.search(r'亲手.{0,3}(?:取|拿|领)|(?:是你|是不是你).{0,10}(?:领走|拿走|送回)|你从柜.{0,6}(?:取|拿)', text):
        taken = next((e for e in physical if e['archiveAct'] == 'pickup' and e['to'] == name), None)
        if taken:
            returned = next((e for e in physical if e['archiveAct'] == 'return' and e['from'] == name), None)
            ack = f'是我在{taken["time"]}从{taken["from"]}手里取的。'
            return (ack + (f'{returned["time"]}我把原件送回了收件柜。' if returned else '我还没有送回。'),
                    (returned or taken)['id'])
        viewed = next((e for e in physical if e['archiveAct'] == 'view'), None)
        if viewed:
            return '我没从柜里取原件。那次我在场：' + viewed['text'], viewed['id']
        return '我没从柜里取过这张原件。', source
    if re.search(r'看过|亲眼见|相片上|照片上|拍摄|年份|认出|认得|辨认.{0,4}人', text):
        view = next((e for e in reversed(physical) if e['archiveAct'] == 'view'), None)
        if view:
            evidence = ('我认出左边的旧邻居，拍摄年份我记不清。' if view['from'] == name
                        else f'我当时在场，听{view["from"]}认出了旧邻居。他说拍摄年份记不清。')
            return f'我在{view["place"]}亲眼看到了原件。' + evidence, view['id']
        report = next((e for e in reversed(own) if e['archiveAct'] == 'followup' and e['to'] == name), None)
        if report:
            return f'我没在辨认现场。{report["from"]}后来写给我：“{report["text"]}”', report['id']
    if name == c['keeper'] and re.search(r'现在|在哪|哪里|去向|还在|还回|归还了吗', text):
        records = [e for e in game.data['log'] if (e.get('archiveAct') == 'inventory' and e['from'] == name)
                   or (e.get('archiveAct') == 'returned' and e['to'] == name)]
        if records and (not physical or int(records[-1]['id'][1:]) > int(physical[-1]['id'][1:])):
            e = records[-1]
            if e['archiveAct'] == 'returned':
                return f'{e["from"]}来信说：“{e["text"]}” 我还要亲自清点。', e['id']
            return f'第{e["day"]}天{e["time"]}交班时，我写的是：' + e['text'], e['id']
    if name == c['keeper'] and re.search(r'谁|转交|托人|找过|借给|找了', text):
        outgoing = [e for e in own if e['from'] == name and e['archiveAct'] in ('invite','errand','recall')]
        if outgoing:
            e = outgoing[-1]
            return f'我写信找过{e["to"]}。我当时写的是：“{e["text"]}”', e['id']
    if re.search(r'通告|公告|贴出来|公开说', text):
        known = c.get('noticesRead', {}).get(name)
        if known:
            post = game.data['log'][int(known[1:])-1]
            return '我在换班板读到的原话是：“' + post['text'] + '”', known
        return '我还没亲眼读到你说的那张通告。', source
    if physical:
        e = physical[-1]
        return '我亲历的最后一件事是：' + e['text'], e['id']
    if not physical and any(e['archiveAct'] == 'accepted' and e['from'] == name for e in own) and re.search(r'取|拿|带走|领|原件在', text):
        e = next(e for e in reversed(own) if e['archiveAct'] == 'accepted' and e['from'] == name)
        return '我答应跑这趟，但还没取到原件。', e['id']
    own_mail = [e for e in own if e['kind'] == 'letter']
    if own_mail:
        e = own_mail[-1]
        return (('我写过：“' if e['from'] == name else f'{e["from"]}告诉我：“') + e['text'] + '”'), e['id']
    return '这张合影我没有亲眼见过，也没收到经手人的消息。我只能确认你刚才来问过。', source
