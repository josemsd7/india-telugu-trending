"""Single-title native metadata badge pilot, using the hero status text field."""
PILOT_ID = 'tt44090225'
LABEL = 'Available in Telugu'

def decorate_pilot(card, evidence):
    # Only the existing dubbed movie pilot; never alter an actual status or artwork.
    if card.get('id') != PILOT_ID or card.get('type') != 'movie' or evidence.get('source') != 'dub':
        return card, None
    if card.get('status'):
        return card, {'id': PILOT_ID, 'state': 'skipped', 'reason': 'existing metadata status'}
    return dict(card, status=LABEL), {'id':PILOT_ID,'state':'provided','field':'status','label':LABEL}
