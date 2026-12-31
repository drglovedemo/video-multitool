"""Another copy of the app is open and does not answer. Whoever starts the app then is asked, once and in plain words, whether that copy may be ended.

- ``silent.py``   the copy that does not answer: is it only busy, does it answer after all, ending it (no Qt; loaded only when it is needed)
- ``ask.py``      the question
- ``texts.py``    its words

``app/handover.py`` notices it: a message that nobody takes, or that is not answered. Nothing is ever ended without the person's yes, and an answer that
comes while the question stands there takes the question away.
"""
