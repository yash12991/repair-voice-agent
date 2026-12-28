"""Optional microphone capture and Gemini Live input transcription.

This is a push-to-talk recording, not continuous listening or telephony.
Only call it when the user explicitly chooses --mic.
"""
import asyncio
import os

async def transcribe_pcm(audio_bytes, *, model=None):
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ.get('GOOGLE_API_KEY'), http_options={'api_version': 'v1beta'})
    config = {'response_modalities': ['AUDIO'], 'input_audio_transcription': {}}
    parts = []
    async with client.aio.live.connect(model=model or os.getenv('GEMINI_LIVE_MODEL', 'gemini-live-1'), config=config) as session:
        await session.send_realtime_input(audio=types.Blob(data=audio_bytes, mime_type='audio/pcm;rate=16000'))
        await session.send_realtime_input(audio_stream_end=True)
        async def receive_turn():
            async for msg in session.receive():
                content = msg.server_content
                if content and content.input_transcription:
                    transcription = content.input_transcription
                    if transcription.text:
                        parts.append(transcription.text)
                    if transcription.finished:
                        break
                if content and content.turn_complete:
                    break
        await asyncio.wait_for(receive_turn(), timeout=30)
    return ''.join(parts).strip()

def record_and_transcribe(seconds=8):
    import sounddevice as sd
    print(f'Recording for {seconds} seconds. Speak now...', flush=True)
    samples = sd.rec(int(seconds * 16000), samplerate=16000, channels=1, dtype='int16')
    sd.wait()
    print('Transcribing...', flush=True)
    text = asyncio.run(transcribe_pcm(samples.tobytes()))
    if not text:
        raise ValueError('No speech was transcribed')
    return text
