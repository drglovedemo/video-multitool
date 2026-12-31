"""The packaged Windows program's very first step: when the app is already open, give it the double-clicked file and quit. PyInstaller
runs this before its own preparations, which load Qt and took most of such a start's time. Anything else, also an error here, leaves the
normal start as it was: ``app.main`` hands over the same way, and ``app/startfail.py`` tells about a start that fails.
Named by ``packager/recipe.py`` (``first_hooks``).

``os._exit``, not ``sys.exit``: nothing is open or unwritten here, and the end of the starter program after ``sys.exit`` takes longer than
the hand-over itself."""


def _first():
    import os
    import sys
    try:
        from app import handover
        done = handover.first(sys.argv[1:])
    except Exception:
        return
    if done:
        os._exit(0)


_first()
del _first
