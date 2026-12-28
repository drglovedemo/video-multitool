"""How downloads connect: an address that does not answer costs seconds, not minutes. Nothing here uses the internet."""
import socket

import pytest

from app.setup import install
from core import web
from tests.pages import need

SIX, FOUR = socket.AF_INET6, socket.AF_INET


@pytest.fixture
def net(monkeypatch):
    """A site with 8 + 4 addresses; ``answers`` says how each one behaves (nothing: silence)."""
    class Net:
        answers, tried = {}, []

    class Line:
        open = 0

        def __init__(self, family, kind, protocol):
            Line.open += 1

        def settimeout(self, seconds):
            self.seconds = seconds

        def connect(self, place):
            net.tried.append((place[0], self.seconds))
            what = net.answers.get(place[0], TimeoutError('timed out'))
            if callable(what):
                what = what(self.seconds)
            if what is not None:
                raise what

        def close(self):
            Line.open -= 1
    net = Net()
    net.answers, net.tried, net.lines = {}, [], Line
    found = [(SIX, socket.SOCK_STREAM, 6, '', (f'six{n}', 443, 0, 0)) for n in range(8)]
    found += [(FOUR, socket.SOCK_STREAM, 6, '', (f'four{n}', 443)) for n in range(4)]
    monkeypatch.setattr(web.socket, 'getaddrinfo', lambda *_args, **_more: found)
    monkeypatch.setattr(web.socket, 'socket', Line)
    return net


def test_the_other_kind_of_address_comes_right_after_one_that_is_silent(net):
    net.answers = {'four0': None}
    line = web.connect(('site', 443), 30)
    assert net.tried == [('six0', web.QUICK), ('four0', web.QUICK)]
    assert line.seconds == 30 and net.lines.open == 1       # reading may take as long as ever; the silent one is closed


def test_a_very_slow_line_gets_the_whole_time_in_the_end(net):
    net.answers = {'six0': lambda seconds: None if seconds == 30 else TimeoutError('timed out')}
    web.connect(('site', 443), 30)
    assert len(net.tried) == 13 and net.tried[-1] == ('six0', 30)


def test_a_site_that_never_answers_ends_with_the_reason_in_bounded_time(net):
    with pytest.raises(TimeoutError):
        web.connect(('site', 443), 30)
    assert sum(seconds for _place, seconds in net.tried) == 12 * web.QUICK + web.PATIENT * 30 and net.lines.open == 0
    net.tried.clear()
    net.answers = {f'{kind}{n}': ConnectionRefusedError('no') for kind in ('six', 'four') for n in range(8)}
    with pytest.raises(ConnectionRefusedError):
        web.connect(('site', 443), 30)
    assert len(net.tried) == 12                             # who says no is not asked twice


def test_a_real_line():
    with socket.create_server(('127.0.0.1', 0)) as server, web.connect(('127.0.0.1', server.getsockname()[1]), 5) as line:
        assert line.gettimeout() == 5 and server.accept()[0].close() is None


@pytest.mark.parametrize('ask', [lambda: install.Web()._open(install.Web()._follow, 'https://site.invalid/a'),
                                 lambda: need('subtitles.engine')._open('https://site.invalid/a')])
def test_every_download_connects_like_this(monkeypatch, ask):
    asked = []

    def refuse(address, *_args, **_more):
        asked.append(address)
        raise ConnectionRefusedError('no')
    monkeypatch.setattr(web, 'connect', refuse)
    with pytest.raises(OSError):
        ask()
    assert asked == [('site.invalid', 443)]
