"""The Mac build of whisper.cpp (packager/whisper_mac.py). Building it for real: the Mac workflow, what=speech."""
import io
import sys

import pytest

from packager import recipe, whisper_mac
from tests.pages import need

engine = need('subtitles.engine')


def test_the_source_is_pinned_to_the_same_version():
    assert engine.VERSION in whisper_mac.SOURCE and len(whisper_mac.SOURCE_SHA256) == 64
    assert whisper_mac.OPTIONS['CMAKE_OSX_DEPLOYMENT_TARGET'] == recipe.MAC_MINIMUM and whisper_mac.OPTIONS['GGML_NATIVE'] == 'OFF'


def test_another_file_is_refused(monkeypatch, tmp_path):
    monkeypatch.setattr(whisper_mac.urllib.request, 'urlopen', lambda *args, **kwargs: io.BytesIO(b'something else'))
    with pytest.raises(SystemExit, match='not the expected file'):
        whisper_mac.fetch(tmp_path / 'source.tar.gz')
    assert not (tmp_path / 'source.tar.gz').exists()


def test_a_mac_download_never_goes_out_without_the_programs(monkeypatch, tmp_path):
    monkeypatch.setattr(whisper_mac, 'PLACE', recipe.ROOT / 'tools/subtitles/not-there')
    monkeypatch.setattr(sys, 'platform', 'win32')
    assert whisper_mac.binaries() == [] and whisper_mac.licence() == []
    monkeypatch.setattr(sys, 'platform', 'darwin')
    with pytest.raises(RuntimeError, match='whisper_mac.py'):
        whisper_mac.binaries()
    with pytest.raises(recipe.LicenceMissing):
        whisper_mac.licence()


def test_without_the_subtitles_page_there_is_nothing_to_build(monkeypatch, tmp_path):
    monkeypatch.setattr(whisper_mac, 'engine', None)
    monkeypatch.setattr(sys, 'platform', 'darwin')
    assert whisper_mac.binaries() == whisper_mac.licence() == whisper_mac.built_problems(tmp_path) == [] and whisper_mac.main() == 0


def test_what_goes_into_the_mac_download(monkeypatch):
    if not all((whisper_mac.PLACE / name).is_file() for name in whisper_mac.PROGRAMS):
        monkeypatch.setattr(whisper_mac.Path, 'is_file', lambda _path: True)
    monkeypatch.setattr(sys, 'platform', 'darwin')
    assert [folder for _, folder in whisper_mac.binaries()] == ['tools/subtitles/mac'] * 2      # where engine.MAC_PROGRAMS looks
    assert whisper_mac.licence()[0][1] == 'licenses/whisper.cpp'
