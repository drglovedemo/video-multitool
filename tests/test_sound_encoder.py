"""AAC is asked for in one place: ffmpeg 9.1 can hang for good while it makes mono sound at a high rate."""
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


def test_mono_aac_stays_where_ffmpeg_does_not_hang():
    assert tracks.encoder('aac', 1, 320, 1) == ['-c:a:1', 'aac', '-b:a:1', '96k'] and tracks.encoder('aac', 1, 64)[-1] == '64k'
    assert tracks.encoder('aac', 2, 320) == ['-c:a', 'aac', '-b:a', '320k'] and tracks.encoder('opus', 1, 128)[-1] == '128k'


@pytest.mark.parametrize('kbps', [48, 96, 192])
@pytest.mark.parametrize('sound, rate', [(VOICE, 44100), (BEEPS, 48000), ('0.125*sin(2*PI*440*t)', 44100)])
def test_mono_sound_that_hung_is_encoded(tmp_path, sound, rate, kbps):
    made = tmp_path / 'made.m4a'
    proc.run([proc.exe('ffmpeg'), '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', f"aevalsrc='{sound}':s={rate}:d=9", '-ar', '48000', '-ac', '1',
              *tracks.encoder('aac', 1, kbps, 0), str(made)], timeout=120)
    assert made.stat().st_size > 10_000
