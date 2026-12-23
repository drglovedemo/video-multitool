"""Sorting files the way people number them. No Qt."""
from __future__ import annotations

import re
from pathlib import Path


def natural_key(path) -> tuple:
    """Sort key: folder, then file name with numbers compared as numbers ("2 clip" before "10 clip"), case ignored."""
    path = Path(path)
    parts = re.split(r'(\d+)', path.name.casefold())
    return str(path.parent).casefold(), [int(part) if part.isdecimal() else part for part in parts]
