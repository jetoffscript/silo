"""Identify originals behind the farm tally and repair queue.

The map exposes stock counts. References lead only to a mayor-addressed
receipt or a publicly signed verification, never a resident-to-resident
message. Earlier harvest mail is authenticated by the sender's structured
'sent:harvest' memory, not by searching everyone's correspondence for words.
"""
import re


OLD_HARVEST = re.compile(r'今天尾渠干到收班，有一畦青菜失收。累计(\d+)畦，今晚只能分半份菜。')
OLD_ROLL = re.compile(r'.+点名：借班到场.+；含常班共验收\d+件，待修(\d+)件。')
OLD_BATCH_REPORT = re.compile(r'其中接着办完了[^。]+（\d+件）。')


def facility_records(data):
    result = {'harvest': [], 'bench': []}
    old_harvest = {note.get('source') for person in data['people'].values()
                   for note in person['memory'] if note.get('tag') == 'sent:harvest'}
    for event in data['log']:
        receipt = event.get('facilityRecord')
        if not isinstance(receipt, dict):
            receipt = {}
        kind, sender, target = event['kind'], event['from'], event['to']
        station = None
        if kind == 'letter' and target == '市长':
            if receipt and receipt.get('kind') == 'harvest':
                station = 'harvest'
            elif receipt and receipt.get('kind') == 'opening':
                station = 'bench'
            elif event['id'] in old_harvest:
                match = OLD_HARVEST.fullmatch(event['text'])
                if match:
                    station, receipt = 'harvest', dict(kind='harvest', count=int(match[1]))
        elif kind == 'report' and sender == '检修台' and target == '市长':
            if receipt and receipt.get('kind') == 'roll':
                station = 'bench'
            else:
                first, stop, extra = event['text'].partition('。')
                match = OLD_ROLL.fullmatch(first + stop)
                if match and (not extra or event.get('repairs') and OLD_BATCH_REPORT.fullmatch(extra)):
                    station, receipt = 'bench', dict(kind='roll', count=int(match[1]))
        elif kind == 'action' and event.get('trainingAction') == 'verified' and event.get('place') == '下层泵房':
            station = 'bench'
            if receipt.get('kind') != 'verified':
                receipt = dict(kind='verified')
        if station:
            row = dict(source=event['id'], day=event['day'], kind=receipt['kind'])
            count = receipt.get('count')
            if type(count) is int and count >= 0:
                row['count'] = count
            result[station].append(row)
    return result
