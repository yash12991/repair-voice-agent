"""Local demo interface. Mock data only; binds to localhost."""
import asyncio
import base64
import json
import logging
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from dotenv import load_dotenv
from app.graph import build_graph
from app.storage import save_run, can_call, list_visits, get_visit, schedule
from app.live_voice import transcribe_pcm
from app.scenarios import CASES, run_case
from app.guardrails import Guardrails
from app.speech import speech_bytes
from app.realtime import start_ws_thread, WS_PORT

load_dotenv()
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
logger = logging.getLogger(__name__)
PAGE = Path(__file__).with_name('web.html')
WORKLET = Path(__file__).with_name('mic-worklet.js')
GUARD = Guardrails()
ALLOWED_ORIGINS = {'http://127.0.0.1:8765', 'http://localhost:8765'}

class Handler(BaseHTTPRequestHandler):
    def _origin_allowed(self):
        return self.headers.get('Origin') in ALLOWED_ORIGINS

    def _send_json(self, code, data, *, no_store=False):
        payload = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        if no_store:
            self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == '/favicon.ico':
            self.send_response(204)
            self.end_headers()
            return
        if parsed.path == '/mic-worklet.js':
            data = WORKLET.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'application/javascript; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)
            return
        if parsed.path == '/cases':
            self._send_json(200, [{'title': c['title'], 'description': c['description']} for c in CASES])
            return
        if parsed.path == '/visits':
            try:
                self._send_json(200, list_visits(), no_store=True)
            except Exception:
                logger.exception('Failed to list visits')
                self._send_json(500, {'error': 'Could not load bookings.'})
            return
        if parsed.path == '/availability':
            try:
                qs = parse_qs(parsed.query)
                visit_id = int(qs['visit_id'][0])
                self._send_json(200, get_visit(visit_id), no_store=True)
            except (KeyError, ValueError) as exc:
                self._send_json(400, {'error': str(exc)})
            except Exception:
                logger.exception('Failed to load availability')
                self._send_json(500, {'error': 'Could not load availability.'})
            return
        if parsed.path == '/schedule':
            try:
                rows = [
                    {'technician': r[0], 'visit_date': str(r[1]), 'slot': r[2], 'customer': r[3], 'status': r[4]}
                    for r in schedule()
                ]
                self._send_json(200, rows, no_store=True)
            except Exception:
                logger.exception('Failed to load schedule')
                self._send_json(500, {'error': 'Could not load schedule.'})
            return
        if parsed.path != '/':
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(PAGE.read_bytes())

    def do_POST(self):
        if not self._origin_allowed():
            self.send_error(403)
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
        except ValueError:
            self.send_error(400)
            return
        if size < 0 or size > (300_000 if self.path == '/transcribe' else 12_000):
            self.send_error(413)
            return
        body = self.rfile.read(size)
        try:
            token = self.headers.get('X-Call-Session', '')
            if self.path == '/session':
                force_new = False
                if body:
                    try:
                        force_new = bool(json.loads(body).get('restart', False))
                    except (json.JSONDecodeError, AttributeError):
                        force_new = False
                token, expires = GUARD.start(self.client_address[0], token, force_new=force_new)
                self._send_json(200, {'token': token, 'expires': expires}, no_store=True)
                return
            if not os.getenv('VERCEL'):
                GUARD.allow(self.client_address[0], token, self.path)
        except ValueError as exc:
            self._send_json(429, {'error': str(exc)})
            return
        try:
            if self.path == '/transcribe':
                result = {'text': asyncio.run(transcribe_pcm(body))}
            elif self.path == '/speak':
                text = str(json.loads(body).get('text', '')).strip()
                if not text or len(text) > 600:
                    raise ValueError('Invalid speech text')
                try:
                    encoded = base64.b64encode(speech_bytes(text)).decode('ascii')
                    result = {'audio': encoded, 'mime_type': 'audio/wav'}
                except RuntimeError:
                    result = {'audio': None, 'fallback': 'browser'}
            elif self.path == '/case':
                index = int(json.loads(body)['index'])
                if index < 0 or index >= len(CASES):
                    raise ValueError('Invalid scenario')
                result = run_case(index)
            elif self.path == '/run':
                data = json.loads(body)
                visit = int(data['visit_id'])
                text = str(data.get('text', ''))
                choice = str(data['choice'])
                transcript = data.get('transcript')
                if not isinstance(transcript, list):
                    transcript = None
                if len(text) > 1500 or choice not in ('1', '2', '3', '7', 'NO_ANSWER'):
                    raise ValueError('Invalid input')
                if not can_call(visit):
                    result = {'decision': 'human_handoff', 'reason': 'Customer requested no further calls.'}
                else:
                    graph_input = {'visit_id': visit, 'raw_input': choice, 'text': text}
                    if transcript:
                        graph_input['transcript'] = [
                            {'speaker': str(t.get('speaker', 'customer')), 'text': str(t.get('text', ''))[:500]}
                            for t in transcript[-20:]
                            if isinstance(t, dict)
                        ]
                    state = build_graph().invoke(graph_input)
                    save_run(state)
                    result = {
                        k: state.get(k)
                        for k in ('outcome', 'details', 'faq_answer', 'decision', 'reason', 'available_slots', 'follow_up')
                    }
            else:
                self.send_error(404)
                return
            self._send_json(200, result)
        except Exception as exc:
            logger.exception('POST %s failed', self.path)
            self._send_json(500, {'error': f'{type(exc).__name__}: operation failed; check the service or configuration.'})

if __name__ == '__main__':
    start_ws_thread()
    print(f'Mock demo available at http://127.0.0.1:8765 (live audio WS: ws://127.0.0.1:{WS_PORT})', flush=True)
    ThreadingHTTPServer(('127.0.0.1', 8765), Handler).serve_forever()
