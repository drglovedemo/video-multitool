"""Whisper as the setup window offers it (``core.toolkit.Extra``): the normal model, with the same fetch as "Write from speech"."""
from __future__ import annotations

from core.toolkit import Extra

from . import engine, texts

MODEL = 'small'


class Whisper(Extra):
    id = 'whisper'

    def texts(self):
        return texts.EXTRA_NAME, texts.EXTRA_ABOUT, texts.EXTRA_PUBLISHER, texts.EXTRA_LATER

    def offered(self):
        return engine.can_run()

    def here(self):
        """Any model will do: who has the more exact one is not asked to fetch the normal one."""
        return any(not engine.missing(model) for model in engine.MODELS)

    def size(self):
        return sum(file.size for file in engine.missing(MODEL))

    def fetch(self, *, progress, cancel, log):
        engine.fetch(MODEL, progress=progress, cancel=cancel, log=log)


EXTRA = Whisper()
