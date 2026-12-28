"""How the app connects to a site it downloads from. No Qt; loaded only when something is downloaded.

A site often has a dozen addresses of two kinds (IPv6, IPv4), and one kind may not answer on some networks. Python tries one after the
other and waits some 20 seconds for each: minutes in which nothing happens and Cancel is not heard. Here the kinds take turns and each address gets
a few seconds, as in a browser; certificates are checked as always (``system.ssl_context``).
"""
from __future__ import annotations

import http.client
import socket
import urllib.request
from itertools import chain, zip_longest

from . import system

QUICK = 4               # seconds for each address
PATIENT = 2             # when none answered in that time (a very slow line): so many of them get the whole time


def connect(address, timeout=None, source_address=None):
    """Like ``socket.create_connection``, but an address that does not answer costs only ``QUICK`` seconds."""
    whole = timeout if isinstance(timeout, (int, float)) else 30
    kinds: dict = {}
    for family, kind, protocol, _name, place in socket.getaddrinfo(*address[:2], 0, socket.SOCK_STREAM):
        kinds.setdefault(family, []).append((family, kind, protocol, place))
    tries = [(one, min(QUICK, whole)) for one in chain.from_iterable(zip_longest(*kinds.values())) if one]
    problem, patient = OSError('no address'), PATIENT
    for one, seconds in tries:                  # it grows while it is gone through
        line = None
        try:
            line = socket.socket(*one[:3])
            line.settimeout(seconds)
            if source_address:
                line.bind(source_address)
            line.connect(one[3])
            line.settimeout(whole)
            return line
        except OSError as error:
            if line is not None:
                line.close()
            problem = error
            if isinstance(error, TimeoutError) and seconds < whole and patient:
                patient -= 1
                tries.append((one, whole))
    raise problem


class _Connection(http.client.HTTPSConnection):
    def __init__(self, *args, **options):
        super().__init__(*args, **options)
        self._create_connection = connect


class Https(urllib.request.HTTPSHandler):
    """For ``urllib.request.build_opener``."""

    def __init__(self):
        super().__init__(context=system.ssl_context())

    def https_open(self, request):
        return self.do_open(_Connection, request, context=self._context)
