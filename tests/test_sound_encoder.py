"""AAC is made in one way everywhere: ffmpeg 9.1's own choice can hang for good where silence turns into a voice."""
import re
from pathlib import Path

from core import proc
from core.encode import tracks

ROOT = Path(__file__).resolve().parent.parent


def test_every_page_takes_the_encoder_from_one_place():
    named = re.compile(r"""['"]-(?:c|codec|acodec)(?::a)?.*['"](?:aac|libopus)['"]""")       # on one line
    wrong = [str(path.relative_to(ROOT)) for folder in ('app', 'core', 'tools') for path in (ROOT / folder).rglob('*.py')
             if 'tests' not in path.parts and named.search(path.read_text('utf-8'))]
    assert wrong == []


# Silence, then something like a voice, again and again. Made mono at 48 kHz and 192 kbit/s, ffmpeg 9.1's own choice never ended with it.
_PITCH = '(110+20*sin(2*PI*2*t))'
VOICE = (f'if(lt(mod(t,3),1.5),0,0.4*(0.6+0.4*sin(2*PI*3*t))*(sin(2*PI*{_PITCH}*t)+0.6*sin(2*PI*2*(110+15*sin(2*PI*2*t))*t)'
         '+0.4*sin(2*PI*5*110*t)+0.08*(random(2)*2-1)))')


def test_silence_and_then_a_voice_is_encoded(tmp_path):
    assert tracks.encoder('aac', 1) == ['-c:a:1', 'aac', '-aac_coder:a:1', 'twoloop'] and tracks.encoder('opus') == ['-c:a', 'libopus']
    made = tmp_path / 'voice.m4a'
    proc.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', f"aevalsrc='{VOICE}':s=44100:d=9", '-ar', '48000', '-ac', '1',
              *tracks.encoder('aac', 0), '-b:a', '192k', str(made)], timeout=120)
    assert made.stat().st_size > 10_000
