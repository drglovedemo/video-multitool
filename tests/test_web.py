"""How downloads connect (core/web.py): a dead IPv6 or IPv4 route costs a moment, Cancel works in every phase, and the certificate is still
checked against the site's name. Everything happens on this computer (tests/sites.py)."""
from __future__ import annotations

import hashlib
import os
import socket
import ssl
import sys
import threading
import time
import urllib.error
from pathlib import Path

import pytest

from app.setup import install
from core import hidden, proc, system, web
from core.errors import Cancelled
from tests.pages import need
from tests.sites import ANSWER, FOUR, SIX, Addresses, Files, site, trusting  # noqa: F401 (a fixture)

QUICK = 2.0                     # "about a second", with room for a busy test computer


@pytest.fixture
def trusted(monkeypatch):
    context = trusting()
    monkeypatch.setattr(system, 'ssl_context', lambda: context)


def get(url: str, cancel=None, timeout: float = 30, start: int = 0) -> bytes:
    request = web.Request(url, agent='test', cancel=cancel, start=start)
    with web.opener().open(request, timeout=timeout) as response:
        return response.read()


# ----- the race -----

@pytest.mark.parametrize('kinds', [(SIX, SIX, FOUR, FOUR), (FOUR, FOUR, SIX, SIX)])
def test_dead_addresses_of_one_kind_cost_a_moment(monkeypatch, site, kinds):
    """IPv6 that leads nowhere and working IPv4, and the other way round."""
    works = site()
    way = Addresses(monkeypatch, *zip(kinds, ('dead', 'dead', works, works)))
    began = time.monotonic()
    assert get(f'http://setup.test:{works.port}/') == b'hello'
    assert time.monotonic() - began < QUICK
    assert way.begun == [(kinds[0], 'dead'), (kinds[2], works)]         # the kinds in turn, no more than needed
    assert way.all_closed()


def test_a_working_first_address_is_used_alone(monkeypatch, site):
    works, other = site(), site()
    way = Addresses(monkeypatch, (SIX, works), (FOUR, other))
    assert get('http://setup.test/') == b'hello'
    assert way.begun == [(SIX, works)]


def test_addresses_that_fail_at_once_are_not_waited_for(monkeypatch, site):
    monkeypatch.setattr(web, 'NEXT_AFTER_S', 60)
    works = site()
    way = Addresses(monkeypatch, (SIX, 'no route'), (FOUR, 'refused'), (SIX, 'no route'), (FOUR, works))
    began = time.monotonic()
    assert get('http://setup.test/') == b'hello'
    assert time.monotonic() - began < QUICK and len(way.begun) == 4 and way.all_closed()


def test_a_real_refusal_is_heard(monkeypatch, site):
    gone, works = site(), site()
    gone.listener.close()
    way = Addresses(monkeypatch, (SIX, gone), (FOUR, works))
    assert get('http://setup.test/') == b'hello' and way.all_closed()


def test_no_address_answers(monkeypatch):
    way = Addresses(monkeypatch, (SIX, 'dead'), (FOUR, 'dead'), (SIX, 'dead'))
    began = time.monotonic()
    with pytest.raises(urllib.error.URLError) as error:
        get('https://setup.test/', timeout=1.0)
    assert isinstance(error.value.reason, TimeoutError)
    assert 0.9 < time.monotonic() - began < 1.0 + QUICK                 # one limit for all of them, not one each
    assert len(way.begun) == 3 and way.all_closed()


def test_the_reason_that_says_most(monkeypatch):
    Addresses(monkeypatch, (SIX, 'no route'), (FOUR, 'refused'), (SIX, 'no route'))
    with pytest.raises(urllib.error.URLError) as error:
        get('https://setup.test/')
    assert isinstance(error.value.reason, ConnectionRefusedError)


def test_a_name_that_is_not_found(monkeypatch):
    def unknown(*_a, **_k):
        raise socket.gaierror(11001, 'getaddrinfo failed')
    monkeypatch.setattr(web.socket, 'getaddrinfo', unknown)
    with pytest.raises(urllib.error.URLError) as error:
        get('https://setup.test/')
    assert isinstance(error.value.reason, socket.gaierror)


def test_the_kinds_take_turns_beginning_with_the_systems_choice():
    def one(kind, name):
        return kind, socket.SOCK_STREAM, 0, '', name
    order = web.in_turn([one(SIX, 'a'), one(SIX, 'b'), one(SIX, 'c'), one(FOUR, 'd')])
    assert [address[4] for address in order] == ['a', 'd', 'b', 'c']


# ----- the certificate -----

def test_the_certificate_is_checked_against_the_name(monkeypatch, site, trusted):
    secure = site(secure=True)
    Addresses(monkeypatch, (SIX, 'dead'), (FOUR, secure))
    assert get('https://setup.test/') == b'hello'
    assert b'Host: setup.test' in secure.questions[0]
    with pytest.raises(urllib.error.URLError) as error:                 # the same server, the same address, another name
        get('https://other.test/')
    assert isinstance(error.value.reason, ssl.SSLCertVerificationError) and 'other.test' in str(error.value.reason)


def test_a_certificate_nobody_here_trusts_is_refused(monkeypatch, site):
    Addresses(monkeypatch, (FOUR, site(secure=True)))
    with pytest.raises(urllib.error.URLError) as error:
        get('https://setup.test/')
    assert isinstance(error.value.reason, ssl.SSLCertVerificationError)


def test_through_a_proxy_the_certificate_is_the_sites_own(monkeypatch, site, trusted):
    proxy = site(secure=True, proxy=True)
    way = Addresses(monkeypatch, (SIX, 'dead'), (FOUR, proxy))
    monkeypatch.setattr(web.urllib.request, 'getproxies', lambda: {'https': f'http://proxy.test:{proxy.port}'})
    monkeypatch.setattr(web.urllib.request, 'proxy_bypass', lambda *_a: False)
    assert get('https://setup.test/') == b'hello' and way.all_closed()
    assert proxy.questions[0].startswith(b'CONNECT setup.test:443')
    with pytest.raises(urllib.error.URLError) as error:
        get('https://other.test/')
    assert isinstance(error.value.reason, ssl.SSLCertVerificationError)


# ----- Cancel -----

def cancelled(token, call, when=None) -> float:
    """Press Cancel 0.3 s after ``when`` is set (or after the start) while ``call`` runs: how long it then took."""
    pressed = []

    def press():
        if when is not None:
            when.wait(10)
        time.sleep(0.3)
        pressed.append(time.monotonic())
        token.cancel()
    threading.Thread(target=press, daemon=True).start()
    with pytest.raises(Cancelled):
        call()
    return time.monotonic() - pressed[0]


def test_cancel_while_looking_the_name_up(monkeypatch):
    go = threading.Event()

    def slow(*_a, **_k):
        go.wait(20)
        return []
    monkeypatch.setattr(web.socket, 'getaddrinfo', slow)
    token = proc.CancelToken()
    assert cancelled(token, lambda: get('https://setup.test/', token)) < 1
    go.set()                                                            # the system answers: that thread ends
    until = time.monotonic() + 5
    while any(thread.name == 'look-up' for thread in threading.enumerate()):
        assert time.monotonic() < until
        time.sleep(0.02)


def test_cancel_while_connecting(monkeypatch):
    way, token = Addresses(monkeypatch, (SIX, 'dead'), (SIX, 'dead'), (FOUR, 'dead')), proc.CancelToken()
    threads = threading.active_count()
    assert cancelled(token, lambda: get('https://setup.test/', token)) < 1
    assert way.all_closed()
    until = time.monotonic() + 5
    while threading.active_count() > threads:
        assert time.monotonic() < until
        time.sleep(0.02)


@pytest.mark.parametrize('phase', ['the secure hello', 'the answer', 'the rest of the download'])
def test_cancel_while_waiting_for_the_site(monkeypatch, site, trusted, phase):
    where = (site(mute=True) if phase == 'the secure hello' else site(answer=None, secure=True) if phase == 'the answer'
             else site(answer=ANSWER.replace(b'5', b'50000'), secure=True))
    Addresses(monkeypatch, (FOUR, where))
    token = proc.CancelToken()
    assert cancelled(token, lambda: get('https://setup.test/', token), where.asked) < 1
    assert where.left.wait(5)                                           # the connection was closed, not left open


def test_a_site_that_falls_silent_is_given_up(monkeypatch, site):
    where = site(answer=None)
    Addresses(monkeypatch, (FOUR, where))
    began = time.monotonic()
    with pytest.raises(TimeoutError):
        get('http://setup.test/', timeout=0.6)
    assert 0.5 < time.monotonic() - began < 0.6 + QUICK and where.left.wait(5)


def test_a_redirect_keeps_cancel(monkeypatch, site):
    last = site(answer=None)
    first = site(answer=f'HTTP/1.1 302 Found\r\nLocation: http://setup.test:{last.port}/\r\nContent-Length: 0\r\n'
                        'Connection: close\r\n\r\n'.encode())
    ways = iter([first, last])
    way = Addresses(monkeypatch, (FOUR, first))
    begin = way.begin
    monkeypatch.setattr(web, '_begin', lambda address: begin((*address[:4], next(ways))))
    token = proc.CancelToken()
    assert cancelled(token, lambda: get('http://setup.test/', token), last.asked) < 1


# ----- one after the other: setup, updates and Whisper -----

@pytest.mark.parametrize('ask', [lambda token: install.Web().text('https://site.invalid/a', token), lambda token: install.Web().pin('https://site.invalid/a', token),
                                 lambda token: install.Web().save('https://site.invalid/a', Path('unused'), None, token),
                                 lambda token: need('subtitles.engine')._open('https://site.invalid/a', token)])
def test_every_download_connects_like_this_and_hears_cancel(monkeypatch, ask):
    Addresses(monkeypatch, (SIX, 'dead'), (FOUR, 'dead'))
    token = proc.CancelToken()
    assert cancelled(token, lambda: ask(token)) < 1


@pytest.fixture
def files(monkeypatch, trusted):
    made = Files({'/file': bytes(range(256)) * 2000})
    Addresses(monkeypatch, (SIX, 'dead'), (FOUR, made))
    yield made
    made.listener.close()


def save(path, *, resume=True, seen=None, token=None):
    return install.Web().save('https://files.test/file', path, lambda done, total: seen.append((done, total)) if seen is not None else None,
                              token or proc.CancelToken(), resume=resume)


def test_a_download_goes_on_where_it_was_cut_off(files, tmp_path):
    whole, seen = files.files['/file'], []
    files.cut = [100_000]
    with pytest.raises(install.SetupFailed) as error:
        save(tmp_path / 'a')
    assert error.value.unreachable and (tmp_path / 'a').read_bytes() == whole[:100_000]
    assert save(tmp_path / 'a', seen=seen) == hashlib.sha256(whole).hexdigest() and (tmp_path / 'a').read_bytes() == whole
    assert files.sent == [('/file', 0), ('/file', 100_000)] and seen[0][0] > 100_000 and seen[-1] == (len(whole), len(whole))


def test_a_site_that_cannot_go_on_sends_it_whole(files, tmp_path):
    whole, files.ranges = files.files['/file'], False
    (tmp_path / 'a').write_bytes(b'something else' * 100)
    assert save(tmp_path / 'a') == hashlib.sha256(whole).hexdigest() and (tmp_path / 'a').read_bytes() == whole


@pytest.mark.parametrize('before', [b'', b'x' * 512_000, b'x' * 600_000])
def test_a_part_that_is_no_part_never_ends_in_a_dead_end(files, tmp_path, before):
    (tmp_path / 'a').write_bytes(before)
    assert save(tmp_path / 'a') == hashlib.sha256(files.files['/file']).hexdigest()


def test_nothing_is_said_of_a_download_before_the_first_byte(files, tmp_path):
    seen = []
    save(tmp_path / 'a', seen=seen)
    assert seen[0][0] > 0


def test_nothing_of_the_internet_is_loaded_at_the_start():
    """It costs start-up time: only what fetches something may load it."""
    root = Path(__file__).resolve().parent.parent
    code = ("import sys; import app.window, app.update.runner, app.setup.runner, app.update.panel; "
            "sys.exit(' '.join({'core.web', 'http.client', 'app.setup.install'} & set(sys.modules)) or 0)")
    ended = hidden.run([sys.executable, '-c', code], cwd=root, capture_output=True, env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'})
    assert ended.returncode == 0, ended.stderr.decode('utf-8', 'replace')
