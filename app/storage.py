from datetime import datetime, timezone
import logging
import os
import psycopg
from pymongo import MongoClient
from app.logic import VALID_SLOTS, format_slot, format_slots

logger = logging.getLogger(__name__)


def _free_slots(cur, day, exclude_visit_id=None):
    slots = []
    for slot in VALID_SLOTS:
        if exclude_visit_id is None:
            row = cur.execute(
                'SELECT 1 FROM technicians t WHERE NOT EXISTS ('
                'SELECT 1 FROM assignments a WHERE a.technician_id=t.id '
                'AND a.visit_date=%s AND a.slot=%s AND a.active) LIMIT 1',
                (day, slot),
            ).fetchone()
        else:
            row = cur.execute(
                'SELECT 1 FROM technicians t WHERE NOT EXISTS ('
                'SELECT 1 FROM assignments a WHERE a.technician_id=t.id '
                'AND a.visit_date=%s AND a.slot=%s AND a.active AND a.visit_id<>%s) LIMIT 1',
                (day, slot, exclude_visit_id),
            ).fetchone()
        if row:
            slots.append(slot)
    return slots


def list_visits():
    with psycopg.connect(os.environ['POSTGRES_DSN']) as db:
        rows = db.execute(
            'SELECT v.id, c.name, v.status, v.visit_date, c.do_not_call, a.slot, t.name '
            'FROM visits v '
            'JOIN customers c ON c.id=v.customer_id '
            'LEFT JOIN assignments a ON a.visit_id=v.id AND a.active '
            'LEFT JOIN technicians t ON t.id=a.technician_id '
            'ORDER BY v.id'
        ).fetchall()
    return [
        {
            'id': r[0],
            'customer_name': r[1],
            'status': r[2],
            'visit_date': str(r[3]),
            'do_not_call': r[4],
            'slot': r[5],
            'slot_label': format_slot(r[5]) if r[5] else None,
            'technician_name': r[6],
        }
        for r in rows
    ]


def get_visit(visit_id):
    with psycopg.connect(os.environ['POSTGRES_DSN']) as db:
        r = db.execute(
            'SELECT v.id, c.name, v.status, v.visit_date, c.do_not_call, a.slot, t.name '
            'FROM visits v '
            'JOIN customers c ON c.id=v.customer_id '
            'LEFT JOIN assignments a ON a.visit_id=v.id AND a.active '
            'LEFT JOIN technicians t ON t.id=a.technician_id '
            'WHERE v.id=%s',
            (visit_id,),
        ).fetchone()
        if not r:
            raise ValueError('Unknown visit ID')
        free = _free_slots(db.cursor(), r[3], exclude_visit_id=visit_id)
    return {
        'id': r[0],
        'customer_name': r[1],
        'status': r[2],
        'visit_date': str(r[3]),
        'do_not_call': r[4],
        'slot': r[5],
        'slot_label': format_slot(r[5]) if r[5] else None,
        'technician_name': r[6],
        'available_slots': free,
        'available_slot_labels': [format_slot(s) for s in free],
    }


def save_run(state):
    """Persist the call and apply schedule changes in one PostgreSQL transaction."""
    with psycopg.connect(os.environ['POSTGRES_DSN']) as db:
        with db.cursor() as cur:
            cur.execute('SELECT customer_id, visit_date FROM visits WHERE id=%s FOR UPDATE', (state['visit_id'],))
            row = cur.fetchone()
            if not row:
                raise ValueError('Unknown visit ID')
            customer_id, day = row
            cur.execute('INSERT INTO call_responses(visit_id,raw_input,outcome) VALUES (%s,%s,%s)', (state['visit_id'], state.get('raw_input'), state['outcome']))
            details = state.get('details') or {}
            if details.get('do_not_call'):
                cur.execute('UPDATE customers SET do_not_call=true WHERE id=%s', (customer_id,))
            if state['decision'] == 'cancel':
                cur.execute("UPDATE visits SET status='cancelled' WHERE id=%s", (state['visit_id'],))
                cur.execute('UPDATE assignments SET active=false WHERE visit_id=%s AND active RETURNING technician_id,visit_date,slot', (state['visit_id'],))
                freed = cur.fetchone()
                if freed:
                    cur.execute("SELECT id,customer_id FROM waiting_list WHERE status='waiting' ORDER BY created_at,id FOR UPDATE SKIP LOCKED LIMIT 1")
                    waiting = cur.fetchone()
                    if waiting:
                        cur.execute("INSERT INTO visits(customer_id,visit_date,status) VALUES (%s,%s,'pending_confirmation') RETURNING id", (waiting[1], freed[1]))
                        new_visit = cur.fetchone()[0]
                        cur.execute('INSERT INTO assignments(visit_id,technician_id,visit_date,slot) VALUES (%s,%s,%s,%s)', (new_visit, *freed))
                        cur.execute("UPDATE waiting_list SET status='assigned' WHERE id=%s", (waiting[0],))
                        state['waiting_list_reason'] = f'Waiting-list entry {waiting[0]} assigned the freed slot in FIFO order, pending confirmation.'
            elif state['decision'] == 'confirm':
                cur.execute('SELECT slot FROM assignments WHERE visit_id=%s AND active', (state['visit_id'],))
                existing = cur.fetchone()
                if not existing:
                    state['decision'], state['reason'] = 'human_handoff', 'There is no active appointment to confirm. A person will review it.'
                elif existing[0] != details.get('preferred_slot'):
                    free = _free_slots(cur, day, exclude_visit_id=state['visit_id'])
                    state['available_slots'] = free
                    req = details.get('preferred_slot')
                    req_text = format_slot(req) if req else 'a different time'
                    if free:
                        state['follow_up'] = True
                        state['decision'] = 'human_handoff'
                        state['reason'] = (
                            f'Your existing appointment is at {format_slot(existing[0])}, not {req_text}. '
                            f'Available slots tomorrow are {format_slots(free)}. Which time would you like to book?'
                        )
                    else:
                        state['decision'] = 'human_handoff'
                        state['reason'] = (
                            f'Your existing appointment remains at {format_slot(existing[0])}. '
                            'No other slots are available tomorrow, so a person will help arrange it.'
                        )
                else:
                    cur.execute("UPDATE visits SET status='confirmed' WHERE id=%s", (state['visit_id'],))
                    state['reason'] = f'Your appointment at {format_slot(existing[0])} tomorrow is confirmed.'
            elif state['decision'] == 'reschedule':
                requested = details.get('preferred_slot')
                # Serialize scheduler decisions; the unique index remains the final safeguard.
                cur.execute('SELECT pg_advisory_xact_lock(814227)')
                free = _free_slots(cur, day, exclude_visit_id=state['visit_id'])
                state['available_slots'] = free
                if requested not in VALID_SLOTS:
                    if free:
                        state['follow_up'] = True
                        state['decision'] = 'human_handoff'
                        state['reason'] = (
                            f'{format_slot(requested) if requested else "That time"} is not one of our standard slots. '
                            f'Available slots tomorrow are {format_slots(free)}. Which time would you prefer?'
                        )
                    else:
                        state['decision'] = 'human_handoff'
                        state['reason'] = 'Requested time is outside the available slots and no slots are open tomorrow.'
                else:
                    cur.execute(
                        'SELECT t.id FROM technicians t WHERE NOT EXISTS ('
                        'SELECT 1 FROM assignments a WHERE a.technician_id=t.id '
                        'AND a.visit_date=%s AND a.slot=%s AND a.active AND a.visit_id<>%s) '
                        'ORDER BY t.id LIMIT 1',
                        (day, requested, state['visit_id']),
                    )
                    available = cur.fetchone()
                    if not available:
                        if free:
                            state['follow_up'] = True
                            state['decision'] = 'human_handoff'
                            state['reason'] = (
                                f'The {format_slot(requested)} slot is full; your original booking remains active. '
                                f'Available slots tomorrow are {format_slots(free)}. Which time would you prefer instead?'
                            )
                        else:
                            state['decision'], state['reason'] = 'human_handoff', 'Requested slot is full and no other slots are available tomorrow; original booking remains active.'
                    else:
                        cur.execute('UPDATE assignments SET active=false WHERE visit_id=%s AND active', (state['visit_id'],))
                        cur.execute('INSERT INTO assignments(visit_id,technician_id,visit_date,slot) VALUES (%s,%s,%s,%s)', (state['visit_id'], available[0], day, requested))
                        cur.execute("UPDATE visits SET status='rescheduled' WHERE id=%s", (state['visit_id'],))
                        state['reason'] = f'Your appointment has been rescheduled to {format_slot(requested)} tomorrow.'
            elif (
                state['decision'] == 'human_handoff'
                and state.get('outcome') == 'confirmed'
                and not details.get('urgent')
                and not details.get('do_not_call')
                and not details.get('cannot_attend')
                and not state.get('faq_answer')
                and not all(details.get(k) for k in ('appliance_problem', 'address_landmark', 'preferred_slot'))
            ):
                missing = []
                if not details.get('appliance_problem'):
                    missing.append('the appliance problem')
                if not details.get('address_landmark'):
                    missing.append('a nearby landmark')
                if not details.get('preferred_slot'):
                    missing.append('whether your scheduled time works')
                state['follow_up'] = True
                state['reason'] = f'Before I confirm, could you share {missing[0]}?'
            elif (
                state['decision'] == 'human_handoff'
                and state.get('outcome') == 'reschedule'
                and not details.get('preferred_slot')
                and not details.get('urgent')
                and not details.get('do_not_call')
                and not details.get('cannot_attend')
                and not state.get('faq_answer')
            ):
                free = _free_slots(cur, day, exclude_visit_id=state['visit_id'])
                state['available_slots'] = free
                if free:
                    state['follow_up'] = True
                    state['reason'] = (
                        f'I did not catch an exact time. Available slots tomorrow are {format_slots(free)}. '
                        'Which time would you like to book?'
                    )
            elif state['decision'] == 'human_handoff' and details.get('cannot_attend') and not details.get('urgent') and not details.get('do_not_call'):
                free = _free_slots(cur, day, exclude_visit_id=state['visit_id'])
                state['available_slots'] = free
                if free:
                    state['follow_up'] = True
                    state['reason'] = (
                        f'No problem — if you cannot make your current slot, available slots tomorrow are {format_slots(free)}. '
                        'Would you like to reschedule to one of those times, or cancel?'
                    )
    try:
        with MongoClient(os.environ['MONGO_URI'], serverSelectionTimeoutMS=3000) as client:
            transcript = state.get('transcript') or [{'speaker': 'customer', 'text': state.get('text', '')}]
            client.repair.agent_runs.insert_one({
                'visit_id': state['visit_id'],
                'outcome': state.get('outcome'),
                'transcript': transcript,
                'extracted_details': state.get('details'),
                'decision': {'type': state['decision'], 'reason': state['reason']},
                'faq_answer': state.get('faq_answer'),
                'handoff_status': state.get('handoff_status'),
                'available_slots': state.get('available_slots'),
                'waiting_list_reason': state.get('waiting_list_reason'),
                'created_at': datetime.now(timezone.utc).isoformat(),
            })
    except Exception as exc:
        logger.exception('MongoDB run logging failed after PostgreSQL commit: %s', exc)

def schedule():
    with psycopg.connect(os.environ['POSTGRES_DSN']) as db:
        return db.execute("SELECT t.name,a.visit_date,a.slot,c.name,v.status FROM assignments a JOIN technicians t ON t.id=a.technician_id JOIN visits v ON v.id=a.visit_id JOIN customers c ON c.id=v.customer_id WHERE a.active AND a.visit_date=CURRENT_DATE+1 ORDER BY t.name,a.slot").fetchall()


def can_call(visit_id):
    with psycopg.connect(os.environ['POSTGRES_DSN']) as db:
        row = db.execute('SELECT c.do_not_call FROM visits v JOIN customers c ON c.id=v.customer_id WHERE v.id=%s', (visit_id,)).fetchone()
        if row is None:
            raise ValueError('Unknown visit ID')
        return not row[0]
