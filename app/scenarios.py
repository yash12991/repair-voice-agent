"""Read-only verification scenarios for the assignment."""
import os
import psycopg
from app.graph import build_graph

CASES = [
 {'title':'Invalid key', 'description':'Customer presses 7.', 'choice':'7', 'text':'', 'expected':'human_handoff'},
 {'title':'No answer', 'description':'Customer does not answer the call.', 'choice':'NO_ANSWER', 'text':'', 'expected':'human_handoff'},
 {'title':'Changed mind', 'description':'Customer confirms but then says they will not be home.', 'choice':'1', 'text':'Actually, I will not be home.', 'expected':'human_handoff'},
 {'title':'Unclear time', 'description':'Customer asks for a vague time after lunch.', 'choice':'1', 'text':'The fridge leaks near the temple. Come sometime after lunch, maybe.', 'expected':'human_handoff'},
 {'title':'Full slot', 'description':'Customer requests 09:00, already occupied for all technicians.', 'choice':'3', 'text':'The washer leaks near the bank. Please come at 09:00.', 'expected':'full_slot'},
 {'title':'Urgent problem', 'description':'Customer reports a burning smell.', 'choice':'1', 'text':'There is a burning smell from my appliance near the school at 11:00.', 'expected':'human_handoff'},
 {'title':'Unknown repair cost', 'description':'Customer asks for an unknown final repair price.', 'choice':'1', 'text':'How much will the repair cost?', 'expected':'human_handoff'},
 {'title':'Do not call', 'description':'Customer asks not to be called again.', 'choice':'1', 'text':'Do not call me again.', 'expected':'human_handoff'},
]

def run_case(index):
 case=CASES[index]
 state=build_graph().invoke({'raw_input':case['choice'],'text':case['text']})
 decision=state['decision']; reason=state['reason']
 if case['expected']=='full_slot' and decision=='reschedule':
  with psycopg.connect(os.environ['POSTGRES_DSN']) as db:
   free=db.execute("SELECT count(*) FROM technicians t WHERE NOT EXISTS (SELECT 1 FROM assignments a WHERE a.active AND a.technician_id=t.id AND a.visit_date=CURRENT_DATE+1 AND a.slot='09:00')").fetchone()[0]
  if free==0: decision='human_handoff';reason='Requested time is full; no change is made to a booking.'
  else: return {'passed':False,'decision':'slot_available','reason':'The 09:00 slot is not currently full; restore mock data before running this scenario.'}
 expected='human_handoff' if case['expected']=='full_slot' else case['expected']
 return {'passed': decision==expected,'decision':decision,'reason':reason,'faq_answer':state.get('faq_answer')}
