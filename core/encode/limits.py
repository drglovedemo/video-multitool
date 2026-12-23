"""Size limits set by other companies. THEY MAY CHANGE AT ANY TIME: this is the only place to edit them.

Looked up on 2026-12-22 (Discord's developer reference, discord.com/nitro and patch notes; the limits of boosted servers only
second-hand). ``target`` is what a file is made to fit: a little less, in plain bytes, so it does not matter whether
"20 MB" is counted in thousands or in 1024s.
"""
from __future__ import annotations

from dataclasses import dataclass

LOOKED_UP = '2026-12-22'
MB = 1_000_000


@dataclass(frozen=True)
class Limit:
    name: str
    megabytes: int      # as the service says it
    target: int         # bytes


DISCORD = {limit.name: limit for limit in (
    Limit('free', 20, 19 * MB),
    Limit('basic', 50, 48 * MB),
    Limit('nitro', 1000, 950 * MB),
    Limit('boosted_50', 50, 48 * MB),
    Limit('boosted_100', 100, 95 * MB),
)}
