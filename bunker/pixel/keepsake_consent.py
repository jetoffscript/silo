"""A named resident may contest a local posting against their own earlier terms."""
import re

from bunker.pixel.keepsakes import ITEMS
from bunker.pixel.society import ON_DUTY


SCOPES = {
    '实物特征': 'features', '实物外观': 'features', '特征': 'features', '刻印': 'features',
    '物主姓名': 'owner', '物主的姓名': 'owner', '持有人姓名': 'owner', '持有人的姓名': 'owner',
    '家里传闻': 'family', '家里的传闻': 'family', '家里的来历': 'family', '家庭口述': 'family',
}


def attributed_scope(text, name, title):
    """Match direct assertions. Questions, quoted rumours and mixed clauses don't establish a claim."""
    actor = rf'{re.escape(name)}(?:本人)?(?:已(?:经)?|明确)?(?:只|仅)?(?:同意|授权|答应)'
    publish = r'(?:公开|刊出|张贴|公布)'
    item = re.escape(title) + r'的?'
    assertion = text.strip().rstrip('。')
    claim = re.fullmatch(actor + publish + item + r'(.+)', assertion)
    if not claim:
        claim = re.fullmatch(actor + r'(?:把|将)' + item + r'(.+?)' + publish, assertion)
    if not claim:
        return set()
    parts = [part.strip() for part in re.split(r'以及|和|及|与|、', claim[1])]
    if any(part not in SCOPES for part in parts):
        return set()
    return {SCOPES[part] for part in parts}


def after_read(game, name, posting):
    """The same wording on another floor cannot affect somebody who hasn't read it."""
    person = game.people[name]
    for key, c in game.data.get('keepsakes', {}).items():
        if name == c['owner']:
            source = c.get('seen')
            signed_scope = c.get('consent')
        elif name == c.get('witness'):
            source = c.get('offered') or c.get('withheld')
            signed_scope = bool(c.get('offered'))
        else:
            continue
        if not source or not any(m['source'] == source for m in person['memory']):
            continue
        item = ITEMS[key][0]
        scope = attributed_scope(posting['text'], name, item)
        disputed = scope - ({'features'} if signed_scope else set())
        if not disputed:
            continue
        # Reprints of the same scope by the same speaker don't cause daily corrections.
        subject = '/'.join([name, posting['from'], *sorted(disputed)])
        answered = c.setdefault('challengedClaims', {})
        if subject in answered:
            return
        if name == c.get('witness') and not signed_scope:
            words = f'我没有递交{item}的署名记录，也没有同意用我的名字公开登记。'
        elif signed_scope:
            words = f'我同意登记的只有{item}的实物特征。没有授权公开物主身份或家里传闻，请以这句为准。'
        else:
            words = f'我当时只同意私下看{item}，没有作出这份通告里写的公开授权。'
        energy = person['energy'] - person['debt'] * 7
        roll = game._roll(name, '回应误引'+key, hour=8)
        if person['shift'] in ON_DUTY or roll >= energy + person['concern']//4:
            action = 'correct_silent'
            e = game._event('decision', name, '', words + '这次只记在自己的簿上。',
                            place=person['place'])
        elif game._roll(name, '选择纠正渠道'+key, hour=8) < person['trust'].get(posting['from'], 50):
            action = 'correct_private'
            e = game._letter(name, posting['from'], words, 'keepsake_correction')
        else:
            action = 'correct_public'
            e = game._post(name, words, 'notice')
            e.update(to=person['place'], postedAt=person['place'])
            person['heard'].append(e['id'])
        e.update(keepsake=key, keepsakeAction=action, because=posting['id'], authoritySource=source)
        game._remember(name, 'keepsake_own_scope', words, e['id'])
        answered[subject] = e['id']
