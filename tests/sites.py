"""Made-up sites on this computer for the tests of downloads: small servers, and addresses that never answer (a socket that never gets
ready). Nothing here uses the internet. The certificate is made on the spot with openssl; without that program the tests that need one are
skipped."""
from __future__ import annotations

import contextlib
import os
import shutil
import socket
import ssl
import tempfile
import threading
import time
from functools import lru_cache
from pathlib import Path

import pytest

from core import hidden, system, web

NAME = 'setup.test'


@lru_cache(maxsize=1)
def certificate() -> str:
    """The path of a certificate for ``*.test`` names with its key, made for this run only."""
    git = shutil.which('git')
    beside_git = [str(folder / place) for folder in (Path(git).parents if git else ()) for place in ('usr/bin', 'mingw64/bin')]
    program = shutil.which('openssl') or shutil.which('openssl', path=os.pathsep.join(beside_git) or None)
    if program is None:
        pytest.skip('needs openssl to make a certificate')
    folder = Path(tempfile.mkdtemp(prefix='sites-'))
    made = hidden.run([program, 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', f'/CN={NAME}', '-addext',
                       f'subjectAltName=DNS:{NAME},DNS:updates.test,DNS:files.test', '-keyout', str(folder / 'key'), '-out', str(folder / 'certificate')],
                      capture_output=True)
    if made.returncode:
        pytest.skip('this openssl makes no certificate')
    whole = folder / 'whole.pem'
    whole.write_bytes((folder / 'key').read_bytes() + (folder / 'certificate').read_bytes())
    return str(whole)


def trusting() -> ssl.SSLContext:
    """The app's own checking context, which also trusts the tests' certificate."""
    context = system.ssl_context()
    context.load_verify_locations(Path(certificate()).with_name('certificate'))
    return context


ANSWER = b'HTTP/1.1 200 OK\r\nContent-Length: 5\r\nConnection: close\r\n\r\nhello'
SIX, FOUR = socket.AF_INET6, socket.AF_INET


class Site:
    """A server on this computer. ``answer``: what it sends once it was asked (None: nothing, ever)."""

    def __init__(self, answer: bytes | None = ANSWER, secure: bool = False, mute: bool = False, proxy: bool = False):
        self.answer, self.mute, self.proxy = answer, mute, proxy        # mute: takes the connection and never says a word, not even hello
        self.context = None
        if secure:
            self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            self.context.load_cert_chain(certificate())
        self.listener = socket.create_server(('127.0.0.1', 0))
        self.port = self.listener.getsockname()[1]
        self.asked, self.left = threading.Event(), threading.Event()    # a question came; the other side has gone
        self.questions: list[bytes] = []
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            try:
                client, _ = self.listener.accept()
            except OSError:
                return
            with contextlib.suppress(OSError), client:
                client.settimeout(20)
                if self.mute:
                    self.asked.set()
                    while client.recv(4096):
                        pass
                    self.left.set()
                    continue
                if self.proxy:                      # it stands between: "CONNECT setup.test:443", then the site itself
                    self.questions.append(client.recv(4096))
                    client.sendall(b'HTTP/1.1 200 Connection established\r\n\r\n')
                if self.context is not None:
                    client = self.context.wrap_socket(client, server_side=True)
                with client:
                    self.questions.append(client.recv(4096))
                    self.asked.set()
                    self._answer(client, self.questions[-1])
                    self.left.set()

    def _answer(self, client, question: bytes):
        if self.answer is not None:
            client.sendall(self.answer)
        if self.answer is not ANSWER:
            while client.recv(4096):
                pass


class Files(Site):
    """A secure site with files: ``files`` {path: bytes}. It can send the rest of one from a byte on, as GitHub does (``ranges``). ``cut``: so
    many bytes of a file are sent and then the line drops, once per entry in the list; ``pause``: seconds between two pieces; ``code``: this
    answer instead; ``leads``: {path: address} it sends on to."""

    def __init__(self, files: dict[str, bytes], *, ranges: bool = True):
        self.files, self.ranges, self.cut, self.pause, self.code, self.leads = files, ranges, [], 0.0, 0, {}
        self.sent: list[tuple[str, int]] = []       # (path, from which byte on)
        super().__init__(secure=True)

    def _answer(self, client, question: bytes):
        lines = question.decode('latin-1').split('\r\n')
        path = lines[0].split(' ')[1].partition('?')[0]
        if path in self.leads:
            return client.sendall(f'HTTP/1.1 302 Found\r\nLocation: {self.leads[path]}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n'.encode())
        if self.code or path not in self.files:
            return client.sendall(f'HTTP/1.1 {self.code or 404} No\r\nContent-Length: 0\r\nConnection: close\r\n\r\n'.encode())
        data, start = self.files[path], 0
        wanted = next((line for line in lines if line.lower().startswith('range:')), '')
        if wanted and self.ranges:
            start = int(wanted.split('=')[1].rstrip('-'))
            if start >= len(data):
                return client.sendall(f'HTTP/1.1 416 No\r\nContent-Range: bytes */{len(data)}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n'
                                      .encode())
        self.sent.append((path, start))
        head = (f'HTTP/1.1 206 Partial Content\r\nContent-Range: bytes {start}-{len(data) - 1}/{len(data)}\r\n' if start else 'HTTP/1.1 200 OK\r\n')
        client.sendall(f'{head}Content-Length: {len(data) - start}\r\nConnection: close\r\n\r\n'.encode())
        end = start + self.cut.pop(0) if self.cut else len(data)
        for place in range(start, min(end, len(data)), 20_000):
            client.sendall(data[place:min(place + 20_000, end)])
            if self.pause:
                time.sleep(self.pause)


@pytest.fixture
def site():
    made = []

    def make(*args, **kwargs) -> Site:
        made.append(Site(*args, **kwargs))
        return made[-1]
    yield make
    for one in made:
        one.listener.close()


class Addresses:
    """Stands in for the look-up and for the way to each address: 'dead' never answers, 'refused' and 'no route' fail at
    once, a Site is connected to. The kind (IPv6, IPv4) is only a label, so this runs on computers without IPv6 too."""

    def __init__(self, monkeypatch, *addresses):
        self.addresses, self.begun, self.sockets = addresses, [], []
        found = [(kind, socket.SOCK_STREAM, 0, '', where) for kind, where in addresses]
        monkeypatch.setattr(web.socket, 'getaddrinfo', lambda *a, **k: found)
        monkeypatch.setattr(web, '_begin', self.begin)
        self.partners = []

    def begin(self, address):
        kind, _type, _protocol, _name, where = address
        self.begun.append((kind, where))
        if where == 'no route':
            raise OSError(web.errno.ENETUNREACH, 'no route')
        if isinstance(where, Site):
            sock = socket.socket(FOUR, socket.SOCK_STREAM)
            sock.setblocking(False)
            problem = sock.connect_ex(('127.0.0.1', where.port))
        else:
            sock, partner = socket.socketpair()
            self.partners.append(partner)
            sock.setblocking(False)
            with contextlib.suppress(BlockingIOError):
                while sock.send(b'x' * 65536):      # full: never ready again, like an address that does not answer
                    pass
            problem = web.errno.ECONNREFUSED if where == 'refused' else web.errno.EINPROGRESS
        self.sockets.append(sock)
        return sock, problem

    def all_closed(self) -> bool:
        """(The winner's socket goes on inside another object, so it counts as closed here too.)"""
        return all(sock.fileno() == -1 for sock in self.sockets)
