"""Where each page stands: in the bar at the top, in the order the person gave it, or under Extras. Only the rules, no Qt: the bar is
``app/navigator.py``, the dragging ``app/tabdrag.py``, and the window keeps the order in the settings (``core.settings.TAB_ORDER``).

What is saved are the pages' ids, all of them: ``{'bar': [...], 'extras': [...]}``; nothing while the order is the standard one, so that a
later version may change that. A page that is not among the saved ones is new: it stands where its own ``order`` puts it.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Place:
    """A page as its own ``tool.py`` wants it. The pages come in the standard order."""
    id: str
    in_bar: bool = True


@dataclass(frozen=True)
class Order:
    bar: tuple[str, ...]
    extras: tuple[str, ...]


def standard(pages: list[Place]) -> Order:
    return Order(tuple(page.id for page in pages if page.in_bar), tuple(page.id for page in pages if not page.in_bar))


def from_saved(pages: list[Place], saved) -> Order:
    """The saved order for the pages there are now. The standard one when what was saved cannot be used."""
    read = _read(saved)
    if read is None:
        return standard(pages)
    here = {page.id for page in pages}
    bar = [page for page in read.bar if page in here]
    under = {page for page in read.extras if page in here}
    for page in pages:                      # in the standard order, so a new one finds a new one before it already in its place
        if page.id not in bar and page.id not in under:
            if page.in_bar:
                bar.insert(_among(pages, bar, page.id), page.id)
            else:
                under.add(page.id)
    return arranged(pages, bar) if bar else standard(pages)


def arranged(pages: list[Place], bar) -> Order:
    """These pages in the bar, all others under Extras: first those that belong there, then those that were put there."""
    under = [page for page in pages if page.id not in bar]
    return Order(tuple(bar), tuple(page.id for page in sorted(under, key=lambda page: page.in_bar)))


def to_save(pages: list[Place], order: Order) -> dict | None:
    return None if order == standard(pages) else {'bar': list(order.bar), 'extras': list(order.extras)}


def everywhere(pages: list[Place], order: Order) -> list[str]:
    """All pages in one row, for what lists them together ("Send to", the list of shortcuts): those in the bar in their order, those under
    Extras at the places among them that they have as standard."""
    line = iter(order.bar)
    return [next(line) if page.id in order.bar else page.id for page in pages]


def _among(pages: list[Place], bar: list[str], new: str) -> int:
    """The place of a page nobody has moved yet: behind the page that stands before it as standard, else before the one behind it."""
    names = [page.id for page in pages]
    at = names.index(new)
    before = next((name for name in reversed(names[:at]) if name in bar), None)
    if before is not None:
        return bar.index(before) + 1
    return next((bar.index(name) for name in names[at + 1:] if name in bar), len(bar))


def _read(saved) -> Order | None:
    """None for anything this app has not written."""
    if not isinstance(saved, dict):
        return None
    lists = saved.get('bar'), saved.get('extras')
    if not all(isinstance(part, list) and all(isinstance(name, str) for name in part) for part in lists):
        return None
    names = [name for part in lists for name in part]
    return Order(*map(tuple, lists)) if len(set(names)) == len(names) else None
