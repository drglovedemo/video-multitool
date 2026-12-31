"""Testing only (``identity.ENV_TRIAL``): one folder stands in for everything of this account's that the app writes outside its own settings,
so a real packaged copy can be tried out without touching any of it: ``Programs``, ``Downloads``, ``Desktop``, ``Start menu``, ``Recycle Bin``,
``registry.json`` and ``opens.json``. Windows' Settings is not opened then. Without that variable nothing here does anything. No Qt."""
from __future__ import annotations

import json
import os
from pathlib import Path

from core import identity


def folder(name: str) -> Path | None:
    """The stand-in for ``name``, or None: this is no trial."""
    base = os.environ.get(identity.ENV_TRIAL)
    return Path(base) / name if base else None


def registry():
    path = folder('registry.json')
    return None if path is None else FileRegistry(path)


def opened_types() -> list[str] | None:
    """Stands in for what Windows or macOS says about which types open with the app: a list in ``opens.json``. None: this is no trial."""
    path = folder('opens.json')
    if path is None:
        return None
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError):
        return []


class FileRegistry:
    """A registry in a file: [[key, name, data], …]."""

    def __init__(self, path: Path):
        self.path = path

    def _read(self) -> dict:
        try:
            return {(key, name): data for key, name, data in json.loads(self.path.read_bytes())}
        except FileNotFoundError:
            return {}

    def _write(self, values: dict):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(json.dumps([[*where, data] for where, data in values.items()], indent=1).encode())

    def set(self, value):
        self._write(self._read() | {(value.key, value.name): value.data})

    def get(self, key: str, name: str):
        return self._read().get((key, name))

    def delete_value(self, key: str, name: str):
        self._write({where: data for where, data in self._read().items() if where != (key, name)})

    def delete_if_empty(self, key: str):
        pass                            # a key without anything in it is not kept here

    def delete_tree(self, key: str):
        self._write({where: data for where, data in self._read().items() if where[0] != key and not where[0].startswith(key + '\\')})
