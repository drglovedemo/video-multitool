"""AAC is made in one way everywhere: ffmpeg's usual ways can hang for good with some sounds of one channel."""
import re
from pathlib import Path

import pytest

from core import proc
from core.encode import tracks

ROOT = Path(__file__).resolve().parent.parent


def test_every_page_takes_the_encoder_from_one_place():
    named = re.compile(r"""['"]-(?:c|codec|acodec)(?::a)?.*['"](?:aac|libopus)['"]""")       # on one line
    wrong = [str(path.relative_to(ROOT)) for folder in ('app', 'core', 'tools') for path in (ROOT / folder).rglob('*.py')
             if 'tests' not in path.parts and named.search(path.read_text('utf-8'))]
    assert wrong == []


# Silence, then something like a voice, again and again: ffmpeg 9.1's usual way (nmr) never ended with it at 192 kbit/s.
_PITCH = '(110+20*sin(2*PI*2*t))'
VOICE = (f'if(lt(mod(t,3),1.5),0,0.4*(0.6+0.4*sin(2*PI*3*t))*(sin(2*PI*{_PITCH}*t)+0.6*sin(2*PI*2*(110+15*sin(2*PI*2*t))*t)'
         '+0.4*sin(2*PI*5*110*t)+0.08*(random(2)*2-1)))')
# Beeps: its way before (twoloop) never ended with these.
BEEPS = 'if(lt(mod(t,1),0.1),0.7*sin(2*PI*880*t),0)'


def test_mono_is_made_in_the_plain_way_and_the_rest_in_the_usual_one():
    assert tracks.encoder('aac', 1, 1) == ['-c:a:1', 'aac', '-aac_coder:a:1', 'fast']
    assert tracks.encoder('aac', 2) == ['-c:a', 'aac'] and tracks.encoder('opus', 1) == ['-c:a', 'libopus']


@pytest.mark.parametrize('kbps', [96, 128, 192])
@pytest.mark.parametrize('sound, rate', [(VOICE, 44100), (BEEPS, 48000), ('0.125*sin(2*PI*440*t)', 44100)])
def test_mono_sound_that_hung_is_encoded(tmp_path, sound, rate, kbps):
    made = tmp_path / 'made.m4a'
    proc.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', f"aevalsrc='{sound}':s={rate}:d=9", '-ar', '48000', '-ac', '1',
              *tracks.encoder('aac', 1, 0), '-b:a', f'{kbps}k', str(made)], timeout=120)
    assert made.stat().st_size > 10_000
