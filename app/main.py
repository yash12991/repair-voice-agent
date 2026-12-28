import argparse
import json
from dotenv import load_dotenv
from app.graph import build_graph
from app.storage import save_run, schedule, can_call
from app.voice import speak

def main():
    parser = argparse.ArgumentParser(description='Mock repair visit agent')
    parser.add_argument('--voice', action='store_true', help='Speak prompts and decisions using macOS text-to-speech')
    parser.add_argument('--mic', action='store_true', help='Record customer details from microphone with Gemini Live')
    args = parser.parse_args()
    load_dotenv()
    say = lambda text: speak(text, enabled=args.voice)
    say('Simulation only. Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.')
    visit = int(input('Mock visit ID (1–10): '))
    if not can_call(visit):
        say('This customer requested no further calls. Please contact a human reviewer.')
        return
    raw = input('Customer key (or NO_ANSWER): ')
    messages = {'1': 'Thank you for confirming. Please provide the appliance problem, landmark, and preferred time.', '2': 'Your cancellation will be recorded.', '3': 'Please provide the appliance problem, landmark, and preferred time for your reschedule.', 'NO_ANSWER': 'No answer was recorded.'}
    say(messages.get(raw.strip().upper(), 'That key is not valid; this call will be reviewed.'))
    text = ''
    if raw in ('1', '3'):
        if args.mic:
            from app.live_voice import record_and_transcribe
            try:
                input('Press Enter to record your mock customer response: ')
                text = record_and_transcribe()
                print('Transcript:', text)
            except Exception as exc:
                print('Voice input unavailable:', type(exc).__name__, '- please type the response.')
                text = input('Customer details/question: ')
        else:
            text = input('Customer details/question (or leave blank): ')
    state = build_graph().invoke({'visit_id':visit,'raw_input':raw,'text':text})
    save_run(state)
    if state.get('faq_answer'):
        say(state['faq_answer'])
    say('Decision: ' + state['decision'].replace('_', ' ') + '. ' + state['reason'])
    print(json.dumps(state, ensure_ascii=False, indent=2))
    print('Tomorrow schedule:')
    for row in schedule(): print(row)

if __name__ == '__main__': main()
