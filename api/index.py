"""Vercel Python serverless entrypoint exposing the Repair Visit Agent HTTP API."""
import os
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.web import Handler as BaseHandler  # noqa: E402


class handler(BaseHandler):
    def _origin_allowed(self):
        origin = self.headers.get('Origin')
        if not origin:
            return False
        host = self.headers.get('Host', '')
        allowed = {
            f'https://{host}',
            f'http://{host}',
            'http://127.0.0.1:8765',
            'http://localhost:8765',
        }
        vercel_url = os.getenv('VERCEL_URL')
        if vercel_url:
            allowed.add(f'https://{vercel_url}')
        return origin in allowed

    def _restore_path(self):
        parsed = urlparse(self.path)
        params = parse_qsl(parsed.query, keep_blank_values=True)
        orig_path = parsed.path
        rest = []
        for k, v in params:
            if k == '__path':
                orig_path = v if v.startswith('/') else '/' + v
            else:
                rest.append((k, v))
        self.path = orig_path + ('?' + urlencode(rest) if rest else '')

    def do_GET(self):
        self._restore_path()
        return super().do_GET()

    def do_POST(self):
        self._restore_path()
        return super().do_POST()
