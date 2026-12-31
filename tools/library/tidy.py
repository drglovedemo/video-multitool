"""Tidy names: what a video could be called, from its title and its file's name. No Qt, and nothing is changed here: ``propose`` only says
it, the page makes it an ordinary edit after a yes. The rules about names are in ``core/tidynames.py``."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from core.tidynames import clean_title, is_file_name, plain, read_name

ALL = ('title', 'show', 'season', 'episode', 'year')
WHERE = {'title': ('title',), 'show': ('show',), 'both': ('title', 'show')}


@dataclass(frozen=True)
class Options:
    clean: bool = True              # "Tides (Official Video) [1080p]" -> "Tides"
    fill: bool = True               # what is empty, from the file's name
    find: str = ''
    replace: str = ''
    where: str = 'both'


@dataclass
class Proposal:
    changes: dict[str, str] = field(default_factory=dict)       # only what would be different
    sure: bool = True               # False: a guess, so its tick is off at first


def propose(now: dict[str, str], stem: str, options: Options, holds=frozenset(ALL)) -> Proposal:
    """``now``: what the boxes say. ``stem``: the file's name without its ending. ``holds``: what this file has a place for."""
    new = {name: (now.get(name) or '').strip() for name in ALL}
    given, sure = dict(new), True

    def fill(said):
        """Put in what is empty, unless the name speaks of another episode than the file does."""
        nonlocal sure
        for name in ('season', 'episode'):
            value = getattr(said, name)
            if value is not None and new[name] and new[name] != str(value):
                return
        for name in ('show', 'season', 'episode', 'year'):
            value = getattr(said, name)
            if not new[name] and value not in (None, '') and name in holds:
                new[name] = str(value)
                sure = sure and said.sure
    if options.clean and new['title']:
        said = read_name(new['title']) if is_file_name(new['title']) else None      # the title is the name of a download
        if said is not None and (not said.show or 'show' in holds):
            fill(said)
            if said.title or not _reads_well(new['title']):
                new['title'] = said.title
        else:
            new['title'] = clean_title(new['title'])
    if options.fill:
        said = read_name(stem)
        if not given['title'] and not new['title'] and said.title and not (said.show and 'show' not in holds):
            new['title'], sure = said.title, sure and said.sure
        same = not given['title'] or plain(said.title or said.show) in (plain(new['title']), plain(new['show']), '')
        if same or said.season is not None or said.episode is not None:
            fill(said)
    if options.clean:
        new['show'] = clean_title(new['show']) if new['show'] else ''
    if options.find:
        wanted = re.compile(re.escape(options.find), re.I)
        for name in WHERE[options.where]:
            changed = ' '.join(wanted.sub(lambda _found: options.replace, new[name]).split())
            if changed or name != 'title':                      # never without a title because of this
                new[name] = changed
    return Proposal({name: value for name, value in new.items() if value != given[name] and name in holds}, sure)


def _reads_well(title: str) -> bool:
    """"Season 2 Episode 7" is no name of a download, though it says an episode."""
    return ' ' in title and clean_title(title) == title
