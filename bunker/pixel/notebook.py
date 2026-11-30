"""Read a single resident's own records, preserving when and how each arrived."""
from bunker.pixel.campaign import Campaign
from bunker.pixel.pursuits import aim


def resident_notebook(world, name):
    if isinstance(world, Campaign):
        person = world.people[name]
        events = {entry['id']: entry for entry in world.data['log']}
        entries = []
        decisions = {record['intent']: record['decision'] for record in world.data['delegations']
                     if record['sender'] == name and 'decision' in record}
        seen = set()
        for note in reversed(person['memory']):
            if note['source'] in seen:
                continue
            original = events.get(note['source'])
            if not original:
                continue
            seen.add(note['source'])
            # Old notebooks recorded the publication time but not the reader's visit.
            time = note.get('time', '' if original['kind'] == 'notice' else original['time'])
            entries.append(dict(day=note['day'], time=time, basis=note['basis'],
                                text=note['text'], source=note['source']))
            if note['source'] in decisions:
                entries[-1]['decision'] = decisions[note['source']]
        entries.sort(key=lambda row: (row['day'], row['time']), reverse=True)
        priority = person['priority'].rstrip('。') + '。我想' + aim(name) + '。'
        energy, debt = person['energy'], person['debt']
    else:
        person = world.game.world.people[name]
        entries = []
        for e in reversed(world.events):
            if name not in (e['from'], e['to']):
                continue
            basis = '本人来往' if e['kind'] in ('letter', 'report') else '现场动作'
            entries.append(dict(e, basis=basis, source=e['id']))
        priority, energy, debt = person.priority, person.energy, None
    return dict(name=name, priority=priority, energy=energy, debt=debt, entries=entries,
                stops=list(reversed(person['whereabouts'])) if isinstance(world, Campaign) else [])
