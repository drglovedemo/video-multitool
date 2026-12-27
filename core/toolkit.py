"""What a page declares (``tools/<name>/tool.py``) and what it receives from the app.

A page is added by adding its folder: everything the app needs to know about it stands in its ``TOOL``. The menu,
"Send to", drops, "Open with", the keyboard shortcuts, Run tests and the tests' own page lists are built from that; no
shared list has to be edited. See docs/contracts/pages.md.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

VIDEO, EXTRAS = 'video', 'extras'           # where a page stands: in the menu's line, or in its Extras menu
KINDS = ('video', 'audio', 'image')         # what ``accepts`` may name (core.media.kind_of)


@dataclass(frozen=True)
class ToolSpec:
    id: str             # short name, the same as the folder's: 'convert'
    title: str          # the page's name in the menu, in the language in use (from the page's own texts)
    order: int          # place in the menu (lower = further left); leave gaps: 10, 20, 30...
    widget: str         # 'package.module:ClassName' of the page, imported only when it is shown
    description: str = ''       # the menu button's tooltip
    section: str = VIDEO
    output: str = ''            # the page's folder inside the output folder; '' when it writes no files
    accepts: tuple[str, ...] = ()       # kinds of files its ``accept_files`` takes: puts it in "Send to"
    icon: str = ''              # its picture in the bar of a look that shows icons (core/icons.py; regular and fill)


@dataclass
class Context:
    """Handed to every page. Pages reach the rest of the app only through this."""
    settings: Any                    # core.settings.Settings
    jobs: Any                        # core.jobs.JobManager
    bus: Any                         # core.bus.Bus
    log: Callable[[str], None]       # write a line to the shared technical log
    guard: Callable[[], Any]         # returns the current core.safety.OutputGuard
