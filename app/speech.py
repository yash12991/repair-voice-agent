"""Gemini speech generation with caching, generate_content API, and fallback."""
import asyncio
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
import hashlib
import io
import logging
import os
import shutil
import subprocess
import tempfile
import wave
from functools import lru_cache
from pathlib import Path
from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

GREETING = 'Hello! Press 1 to confirm tomorrow’s visit, 2 to cancel, or 3 to reschedule. You can also type or say your choice.'
CACHE_DIR = Path('/tmp/.voice_cache') if os.getenv('VERCEL') else (Path(__file__).resolve().parent.parent / '.voice_cache')
STANDARD_PROMPTS = {
    GREETING,
    'Thank you for confirming. What is the appliance problem?',
    'I can help with your reschedule. What is the appliance problem?',
    'What landmark is near your address?',
    'What time would you prefer tomorrow?',
    'I’ll record your cancellation.',
    'Sorry, please choose 1 to confirm, 2 to cancel, or 3 to reschedule.',
}
TTS_TIMEOUT_SECONDS = float(os.getenv('GEMINI_TTS_TIMEOUT', '10'))
DEFAULT_TTS_MODELS = ('gemini-3.8-flash-tts', 'gemini-2.5-flash-preview-tts', 'gemini-3.8-flash-lite-tts')

def cache_file(text):
    if text == GREETING:
        return CACHE_DIR / 'greeting.wav'
    if text in STANDARD_PROMPTS or len(text) <= 240:
        return CACHE_DIR / (hashlib.sha256(text.encode()).hexdigest() + '.wav')
    return None

def _pcm_to_wav(pcm_bytes, rate=24000, channels=1, sampwidth=2):
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sampwidth)
        wf.setframerate(rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()

def _tts_models():
    configured = os.getenv('GEMINI_TTS_MODEL')
    if configured:
        return (configured,) + tuple(m for m in DEFAULT_TTS_MODELS if m != configured)
    return DEFAULT_TTS_MODELS

def _api_keys():
    keys = []
    for env_name in ('GOOGLE_API_KEY', 'GOOGLE_API_KEY_FALLBACK'):
        val = (os.getenv(env_name) or '').strip()
        if val and val not in keys:
            keys.append(val)
    return keys or [None]

def _gemini_tts(text):
    last_exc = None
    for api_key in _api_keys():
        client = genai.Client(api_key=api_key, http_options={'api_version': 'v1beta', 'timeout': int(TTS_TIMEOUT_SECONDS * 1000)})
        for model in _tts_models():
            try:
                resp = client.models.generate_content(
                    model=model,
                    contents=text,
                    config=types.GenerateContentConfig(
                        response_modalities=['AUDIO'],
                        speech_config=types.SpeechConfig(
                            voice_config=types.VoiceConfig(
                                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name='Kore')
                            )
                        ),
                    ),
                )
                part = resp.candidates[0].content.parts[0]
                inline = part.inline_data
                if not inline or not inline.data:
                    raise ValueError('Empty speech output')
                data = inline.data
                if data[:4] == b'RIFF':
                    return data
                mime = (inline.mime_type or '').lower()
                if 'l16' in mime or 'pcm' in mime:
                    rate = 24000
                    for token in mime.split(';'):
                        if token.strip().startswith('rate='):
                            rate = int(token.split('=', 1)[1])
                    return _pcm_to_wav(data, rate=rate)
                raise ValueError(f'Unexpected speech audio format: {mime}')
            except Exception as exc:
                logger.warning('Gemini TTS model %s failed (%s).', model, type(exc).__name__)
                last_exc = exc
    raise last_exc or RuntimeError('All Gemini TTS models failed')

def _gemini_live_tts(text, model=None):
    """Fallback to Gemini Live native audio (separate quota from REST TTS)."""
    async def _run(api_key):
        client = genai.Client(api_key=api_key, http_options={'api_version': 'v1beta'})
        config = {
            'response_modalities': ['AUDIO'],
            'speech_config': {'voice_config': {'prebuilt_voice_config': {'voice_name': 'Kore'}}},
            'system_instruction': 'You are a text-to-speech voice. Read the exact text provided by the user verbatim in English. Do not add, remove, or answer any words.',
        }
        chunks = []
        async with client.aio.live.connect(model=model or os.getenv('GEMINI_NATIVE_AUDIO_MODEL', 'gemini-3.1-flash-live-preview'), config=config) as session:
            await session.send_client_content(turns={'role': 'user', 'parts': [{'text': text}]}, turn_complete=True)
            async for msg in session.receive():
                sc = msg.server_content
                if sc and sc.model_turn:
                    for part in sc.model_turn.parts:
                        if part.inline_data and part.inline_data.data:
                            chunks.append(part.inline_data.data)
                if sc and sc.turn_complete:
                    break
        pcm = b''.join(chunks)
        if not pcm:
            raise ValueError('Empty Gemini Live audio output')
        return _pcm_to_wav(pcm, rate=24000)

    last_exc = None
    for api_key in _api_keys():
        try:
            return asyncio.run(asyncio.wait_for(_run(api_key), timeout=TTS_TIMEOUT_SECONDS * 2))
        except Exception as exc:
            logger.warning('Gemini Live TTS key failed (%s).', type(exc).__name__)
            last_exc = exc
    raise last_exc or RuntimeError('All Gemini Live TTS keys failed')

def _local_say_wav(text):
    say = shutil.which('say')
    afconvert = shutil.which('afconvert')
    if not say or not afconvert:
        raise RuntimeError('Local speech fallback unavailable')
    with tempfile.TemporaryDirectory() as tmp:
        aiff_path = Path(tmp) / 'speech.aiff'
        wav_path = Path(tmp) / 'speech.wav'
        subprocess.run([say, '-o', str(aiff_path), text], check=True, timeout=10)
        subprocess.run([afconvert, '-f', 'WAVE', '-d', 'LEI16@22050', str(aiff_path), str(wav_path)], check=True, timeout=10)
        data = wav_path.read_bytes()
        if data[:4] != b'RIFF':
            raise ValueError('Unexpected fallback audio format')
        return data

@lru_cache(maxsize=64)
def speech_bytes(text):
    cache = cache_file(text)
    if cache and cache.is_file():
        data = cache.read_bytes()
        if data[:4] == b'RIFF':
            return data
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        future = pool.submit(_gemini_tts, text)
        data = future.result(timeout=TTS_TIMEOUT_SECONDS * 2)
        if cache:
            try:
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_bytes(data)
            except OSError as cache_exc:
                logger.warning('Skipping speech disk cache write: %s', cache_exc)
        return data
    except (FutureTimeout, Exception) as exc:
        logger.warning('Gemini REST TTS unavailable (%s); trying Gemini Live audio.', type(exc).__name__)
        try:
            data = _gemini_live_tts(text)
            if cache:
                try:
                    cache.parent.mkdir(parents=True, exist_ok=True)
                    cache.write_bytes(data)
                except OSError as cache_exc:
                    logger.warning('Skipping speech disk cache write: %s', cache_exc)
            return data
        except Exception as live_exc:
            logger.warning('Gemini Live TTS unavailable (%s); falling back to local speech.', type(live_exc).__name__)
            return _local_say_wav(text)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
