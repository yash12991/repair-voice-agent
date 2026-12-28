"""Optional local macOS text-to-speech for the text simulation."""
import shutil
import subprocess

def speak(message, *, enabled=False):
    print(message, flush=True)
    if not enabled:
        return
    say = shutil.which('say')
    if not say:
        print('Spoken output is unavailable: macOS speech utility not found.', flush=True)
        return
    try:
        subprocess.run([say, message], check=True)
    except (OSError, subprocess.CalledProcessError):
        print('Spoken output failed; continuing with text.', flush=True)
