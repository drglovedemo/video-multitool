"""Size and length limits set by other companies. THEY MAY CHANGE AT ANY TIME: this is the only place to edit them.

Looked up on 2026-12-22 (Discord's developer reference, discord.com/nitro and patch notes; the limits of boosted servers only
second-hand). ``target`` is what a file is made to fit: a little less, in plain bytes, so it does not matter whether
"20 MB" is counted in thousands or in 1024s.
"""
from __future__ import annotations

import math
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


# ----- e-mail -----
# Looked up on 2026-12-27. Gmail's help: 25 MB for personal accounts. Outlook.com: 20 or 25 MB, depending on who says it. A file grows
# by about a third on its way through e-mail, so this much fits in both.
EMAIL_MB = 14


# ----- how long a video may be (hints only, never a block) -----
# Looked up on 2026-12-22. Official: YouTube Help (Shorts: up to 3 minutes, square or upright; a Short over 1 minute with music
# that Content ID claims is blocked), Instagram's help (Reels over 3 minutes are not recommended to people who do not follow
# the account). Second-hand: 60 seconds for one Story; 3 minutes as the length every TikTok account may post. Sources
# contradict each other on the longest Reel there can be, so none is stated anywhere in the app.
STORY_SECONDS = 60
SHORTS_SECONDS = 180
SHORTS_CLAIMED_MUSIC_SECONDS = 60
REELS_SHOWN_TO_ALL_SECONDS = 180
TIKTOK_EVERY_ACCOUNT_SECONDS = 180


# ----- a size somebody types -----
_UNITS = (('kb', 1000), ('mb', MB), ('gb', 1000 * MB), ('k', 1000), ('m', MB), ('g', 1000 * MB))


def read_size(text: str, least: int, most: int) -> int | None | bool:
    """What is typed beside "Fit under": bytes for "20", "20 MB", "1,5 GB" or "500 kb"; None when nothing is typed (no limit); False when it
    is no size, or not one from ``least`` to ``most``."""
    typed = text.strip().lower().replace(',', '.')
    if not typed:
        return None
    unit = MB
    for name, value in _UNITS:
        if typed.endswith(name):
            typed, unit = typed[:-len(name)].strip(), value
            break
    try:
        size = float(typed) * unit
    except ValueError:
        return False
    return round(size) if math.isfinite(size) and least <= size <= most else False
