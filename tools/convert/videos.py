"""One video of Convert's list: what is known of it, how far it is, and the words for it. No Qt, so that thousands of them cost next to
nothing; ``rows.Row`` shows those in sight."""
from __future__ import annotations

from pathlib import Path

from core import words
from core.encode import Damaged, TooShort
from core.errors import MediaError

from . import logic, texts

READING, READY, WAITING, WORKING, DONE, FAILED, STOPPED = STATES = (
    'reading', 'ready', 'waiting', 'working', 'done', 'failed', 'stopped')
BEFORE = (READY, WAITING, STOPPED)          # what it will become is still to come
QUEUED = (WAITING, WORKING)


class Video:
    """``told(video, moved)`` is called after each change; ``moved``: only its percentage and the time left are other ones."""
    __slots__ = ('key', 'path', 'into', 'clip', 'made', 'error', 'foreseen', 'foreseen_with', 'made_with', 'state', 'percent', 'left', 'turn', 'told')

    def __init__(self, key: int, path, into: tuple[str, ...] = (), told=None):
        self.key, self.path, self.into = key, Path(path), into      # ``into``: the folders it came in, for "Keep folders"
        self.clip = self.made = self.error = None
        self.foreseen = self.foreseen_with = None       # logic.Foreseen before it is converted, and the settings that is for
        self.made_with = None                           # the settings it was last converted with, and whether next to the original
        self.state, self.percent, self.left = READING, 0.0, None
        self.turn = 0                                   # when it was made: the newest has the highest number
        self.told = told

    def _tell(self, moved: bool = False):
        if self.told is not None:
            self.told(self, moved)

    # ----- what happened -----
    def set_clip(self, clip):
        self.clip = clip
        self.set_state(READY)

    def forget(self):
        """What was read of it takes memory. What was made of it is not forgotten."""
        if self.state in (READY, STOPPED, *QUEUED):
            self.clip = self.foreseen = self.foreseen_with = None
            self.state = READING

    def set_state(self, state: str, *, percent: float = 0.0, made=None, error=None):
        self.state, self.percent, self.left = state, percent, None
        self.made, self.error = made, error
        self._tell()

    def fail(self, error: Exception):
        """Where it broke: the place the engine names, else how far it was."""
        reached, seconds = self.percent / 100, self.clip.seconds if self.clip else None
        at = error.at if isinstance(error, Damaged) else error.made if isinstance(error, TooShort) else None
        if at is not None and seconds:
            reached = min(0.99, at / seconds)
        self.set_state(FAILED, percent=reached * 100, error=error)

    def moved(self, percent: float, left: float | None):
        self.percent, self.left = percent, left
        self._tell(moved=True)

    # ----- what can be done with it -----
    def rescued_at(self) -> int | None:
        """The part before the damage can be saved: up to this second."""
        return logic.rescued_at(self.error) if self.state == FAILED and self.clip is not None else None

    def needs_file(self) -> bool:
        """The file itself is the problem: trying again would not help."""
        return self.clip is None or isinstance(self.error, (Damaged, MediaError))

    def result(self) -> Path:
        """What "Send to" and Play hand on: the new file, before that the original."""
        return Path(self.made.path) if self.state == DONE else self.path

    def action(self) -> str:
        """The words on the button in its line; '' for none."""
        if self.state == DONE:
            return texts.SHOW_FILE
        if self.state != FAILED:
            return ''
        until = self.rescued_at()
        return texts.SAVE_UP_TO.format(time=words.clock(until)) if until else texts.CHOOSE_FILE if self.needs_file() else texts.TRY_AGAIN

    # ----- in words -----
    def how(self) -> str:
        return texts.ROW_PERCENT.format(percent=int(self.percent)) if self.state == WORKING else getattr(texts, self.state.upper())

    def spoken(self) -> str:
        return texts.ROW_NAME.format(name=self.path.name, state=self.how())

    def problem(self) -> str:
        """Why it was not converted, or cannot be with the choices made now."""
        if self.state == FAILED:
            return str(self.error or '')
        return self.foreseen.problem if self.state in BEFORE and self.foreseen is not None else ''

    def expected(self) -> str:
        """What will become of it: "about 96 MB after"."""
        coming = self.foreseen if self.state in BEFORE else None
        if coming is None or coming.problem:
            return ''
        return texts.COPIED if coming.copied else texts.AFTER.format(size=logic.about(coming.bytes))

    def notes(self) -> tuple[str, ...]:
        return self.made.notes if self.made else ()

    def facts(self) -> str:
        """"1920×1080  2:10  812 MB"; once it is done the size stands beside the new one."""
        if self.clip is None:
            return ''
        return self._shape() + (f'  {words.size(self.clip.size)}' if self.state != DONE else '')

    def _shape(self) -> str:
        video, seconds = self.clip.video, self.clip.seconds
        return f'{video.width}×{video.height}' + (f'  {words.clock(seconds)}' if seconds else '')

    def details(self) -> str:
        """All there is to know about it, to read and to copy."""
        parts = []
        if self.error is not None:
            parts += [str(self.error), getattr(self.error, 'details', '')]
        elif self.problem():
            parts.append(self.problem())
        elif self.expected():
            parts.append(texts.DETAILS_EXPECTED.format(facts=self.expected()))
        if self.made is not None:
            parts += self.made.notes
            parts.append('\n'.join([texts.DETAILS_MADE.format(facts=words.size(self.made.size)), str(self.made.path)]))
        facts = f'{self._shape()}  {words.size(self.clip.size)}' if self.clip is not None else ''
        parts.append('\n'.join([texts.DETAILS_ORIGINAL.format(facts=facts).rstrip(), str(self.path)]))
        return '\n\n'.join(part for part in parts if part)
