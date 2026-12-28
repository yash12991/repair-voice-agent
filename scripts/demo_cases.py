"""Run the eight assignment scenarios against seeded mock data and configured services.
This modifies mock visits. On a fresh Docker volume, use visits 1-8; override with --start.
"""
import argparse
import json
from dotenv import load_dotenv
from app.graph import build_graph
from app.storage import save_run

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--start', type=int, default=1, help='First of eight consecutive mock visit IDs')
    args = parser.parse_args()
    load_dotenv('.env')
    cases = [
        ('invalid key', '7', ''),
        ('no answer', 'NO_ANSWER', ''),
        ('cannot attend after confirmation', '1', 'Actually, I will not be home.'),
        ('vague preferred time', '1', 'The fridge is leaking, near the temple. Come sometime after lunch, maybe.'),
        ('requested slot already full', '3', 'The washer leaks, near the bank. Please come at 09:00.'),
        ('burning smell', '1', 'There is a burning smell from my appliance, near the school, at 11:00.'),
        ('unknown repair cost', '1', 'How much will the repair cost?'),
        ('do not call', '1', 'Do not call me again.'),
    ]
    graph = build_graph()
    for index, (label, key, text) in enumerate(cases):
        try:
            state = graph.invoke({'visit_id': args.start + index, 'raw_input': key, 'text': text})
            save_run(state)
            print(json.dumps({'case':label,'outcome':state['outcome'],'decision':state['decision'],'reason':state['reason'],'faq_answer':state.get('faq_answer')},ensure_ascii=False), flush=True)
        except Exception as exc:
            print(json.dumps({'case':label,'error':type(exc).__name__}), flush=True)

if __name__ == '__main__': main()
