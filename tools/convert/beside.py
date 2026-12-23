"""The result next to its original instead of in the output folder. No Qt."""
from __future__ import annotations

from pathlib import Path

from core import safety
from core.errors import FileProblem, file_problem

from . import texts


class Beside:
    """What ``encode.make`` needs of an OutputGuard, for one video: the work happens in the output folder as always, only the
    finished file goes into the folder of the original. Never in place of anything (``OutputGuard.publish_beside``).

    ``note``: what the user should know when it ended up in the output folder after all."""

    def __init__(self, guard, original):
        self.guard, self.original, self.note = guard, Path(original), ''
        self.workspace, self.folder = guard.workspace, guard.folder

    def check_room(self, size: int):
        """Before the work: is there room, and can anything be saved there at all?"""
        self.guard.check_room(size)
        if not self.original.is_file():
            return                              # reading it says so in better words
        try:
            self.guard.check_beside(self.original)
        except (FileProblem, OSError) as error:
            raise FileProblem(texts.BESIDE_CANNOT) from error
        try:
            self.guard.check_room(size, safety.resolve(self.original).parent)
        except FileProblem as error:
            raise FileProblem(texts.BESIDE_NO_ROOM) from error

    def finalize(self, temp, folder, filename: str, *, source=None, kind: str = '', cancel=None) -> Path:
        try:
            return self.guard.publish_beside(temp, self.original, filename, kind=kind, cancel=cancel)
        except (FileProblem, OSError) as error:         # the drive was pulled out, say: the work is not thrown away
            made = self.guard.finalize(temp, folder, filename, source=source, kind=kind, cancel=cancel)
            why = error if isinstance(error, FileProblem) else file_problem(error)
            self.note = f'{texts.BESIDE_NOT} {why or ""}'.rstrip()
            return made
