"""Player-facing event visibility. Changing seats never advances the world."""


def visible_to_mayor(e):
    if e.get('private'):
        return False
    if e.get('photo') in ('seen','copy','signed','departure','receipt_read'):
        return False
    if e.get('tableAction'):
        return False
    if e.get('kind') in ('letter', 'talk'):
        return '市长' in (e.get('from'), e.get('to'))
    if e.get('kind') == 'report':
        return e.get('to') == '市长' or e.get('public') is True
    return e.get('kind') in ('action', 'notice')


def mayor_view(state):
    """Project public activity and mayor correspondence from the same world."""
    return dict(state, events=[e for e in state['events'] if visible_to_mayor(e)])
