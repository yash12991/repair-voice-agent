"""Deterministic policies independent of the language model."""
VALID_SLOTS = ('09:00', '11:00', '14:00', '16:00')

def format_slot(slot):
    """Format 24-hour HH:MM slot into readable 12-hour form for speech."""
    if not slot or ':' not in slot:
        return str(slot or '')
    hour, minute = (int(x) for x in slot.split(':', 1))
    suffix = 'AM' if hour < 12 else 'PM'
    h12 = hour % 12 or 12
    return f'{h12}:{minute:02d} {suffix}'

def format_slots(slots):
    items = [format_slot(s) for s in slots]
    if not items:
        return 'none'
    if len(items) == 1:
        return items[0]
    return ', '.join(items[:-1]) + ' or ' + items[-1]

def classify_call(raw):
    if raw is None or raw.strip().upper() == 'NO_ANSWER':
        return 'no_answer'
    return {'1': 'confirmed', '2': 'cancelled', '3': 'reschedule'}.get(raw.strip(), 'invalid_input')

def decide(outcome, details=None):
    details = details or {}
    if details.get('do_not_call'):
        return 'human_handoff', 'Customer requested no further calls.'
    if details.get('urgent'):
        return 'human_handoff', 'Customer reported a potentially urgent appliance issue.'
    if details.get('cannot_attend'):
        return 'human_handoff', 'Customer cannot attend; cancellation or rescheduling needs clarification.'
    if outcome in ('no_answer', 'invalid_input'):
        return 'human_handoff', f'Call outcome requires follow-up: {outcome}.'
    if outcome == 'cancelled':
        return 'cancel', 'Customer explicitly cancelled the visit.'
    if outcome == 'reschedule':
        if not details.get('preferred_slot'):
            return 'human_handoff', 'Exact preferred time is missing or unclear.'
        return 'reschedule', 'Requested time collected; check slot availability.'
    if not all(details.get(k) for k in ('appliance_problem', 'address_landmark', 'preferred_slot')):
        return 'human_handoff', 'Problem, landmark or exact preferred time is missing or unclear.'
    return 'confirm', 'Details collected; check the requested slot against availability.'
