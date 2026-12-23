"""What a file tells: one finding each. No Qt."""
from __future__ import annotations

from dataclasses import dataclass

from core.errors import MultitoolError


class PrivateError(MultitoolError):
    names_files = True


@dataclass(frozen=True)
class Finding:
    kind: str           # a key of texts.KINDS
    says: str           # what is shown
    raw: str = ''       # the words as the file holds them: the copy is searched for them


def add(findings: list, kind: str, says, raw: str = ''):
    says = ' '.join(str(says).replace('\x00', ' ').split())
    if says and not any(one.kind == kind and one.says == says for one in findings):
        findings.append(Finding(kind, says[:200], raw))
