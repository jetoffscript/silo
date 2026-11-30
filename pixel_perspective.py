"""Player-facing event visibility. Changing seats never advances the world."""


def mayor_view(state):
    """Project public activity and mayor correspondence from the same world."""
    def available(e):
        if e.get('photo') in ('seen','copy','signed','departure','receipt_read'):
            return False
        if e.get('tableAction'):
            return False
        if e.get('kind') in ('letter', 'talk'):
            return '市长' in (e.get('from'), e.get('to'))
        if e.get('kind') == 'report':
            return e.get('to') == '市长' or e.get('public') is True
        return e.get('kind') in ('action', 'notice')

    return dict(state, events=[e for e in state['events'] if available(e)])
