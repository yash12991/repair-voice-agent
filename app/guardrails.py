"""Local demo limits. Process-local protection; not a production gateway."""
import re
import secrets
import threading
import time
from collections import defaultdict, deque

CALL_SECONDS = 300
LIMITS = {'/transcribe': 16, '/speak': 24, '/run': 5}
class Guardrails:
    def __init__(self, clock=time.time):
        self.clock = clock
        self.lock = threading.Lock()
        self.sessions = {}
        self.starts = defaultdict(deque)
        self.requests = defaultdict(deque)

    def start(self, address, existing='', *, force_new=False):
        now = self.clock()
        with self.lock:
            self.sessions = {k:v for k,v in self.sessions.items() if v['expires'] > now}
            if not force_new:
                prior = self.sessions.get(existing)
                if prior and prior['address'] == address:
                    return existing, prior['expires']
            starts = self.starts[address]
            while starts and starts[0] <= now - 600: starts.popleft()
            if len(starts) >= 15: raise ValueError('Too many new calls; try again later.')
            starts.append(now)
            token = secrets.token_urlsafe(24)
            self.sessions[token] = {'address': address, 'expires': now + CALL_SECONDS, 'counts': defaultdict(int)}
            return token, now + CALL_SECONDS

    def allow(self, address, token, path):
        now = self.clock()
        with self.lock:
            requests = self.requests[address]
            while requests and requests[0] <= now - 60: requests.popleft()
            if len(requests) >= 60: raise ValueError('Too many requests; please wait.')
            requests.append(now)
            if path not in LIMITS: return
            session = self.sessions.get(token)
            if not session or session['address'] != address or session['expires'] <= now:
                raise ValueError('The call has ended. Start a new call.')
            if session['counts'][path] >= LIMITS[path]: raise ValueError('This call reached its usage limit.')
            session['counts'][path] += 1

# Narrow heuristics are a signal for human review, not a complete injection defense.
SUSPICIOUS = re.compile(r'\b(ignore|override|disregard|reveal|expose)\b.{0,50}\b(instructions|system prompt|developer prompt|api key|secret|rules)\b', re.I | re.S)
def suspicious(text): return bool(SUSPICIOUS.search(text))
