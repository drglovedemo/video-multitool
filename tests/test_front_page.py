"""The front page and the pages split from it: every link and picture leads somewhere, and README.md stays a front page."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PAGES = ('README.md', 'docs/guide.md', 'docs/from-source.md', 'docs/packaging.md', 'ARCHITECTURE.md')
MOST_LINES, MOST_WORDS = 68, 764        # no longer than a glance: the details belong in docs/guide.md


def anchors(text: str) -> set[str]:
    """What GitHub calls each heading in a link."""
    return {re.sub(r'[^\w\- ]', '', line.lstrip('#').strip().lower()).replace(' ', '-') for line in text.splitlines()
            if re.match(r'#{1,6} ', line)}


def targets(text: str) -> list[str]:
    """What every link and picture points at (a badge is a picture inside a link: both are found)."""
    return re.findall(r'\]\(([^)\s]+)\)', text)


@pytest.mark.parametrize('page', PAGES)
def test_links_inside_the_project_lead_somewhere(page):
    text = (ROOT / page).read_text(encoding='utf-8')
    for target in targets(text):
        if target.startswith('http'):
            continue
        name, _, heading = target.partition('#')
        to = (ROOT / page).parent / name if name else ROOT / page
        assert to.exists(), f'{page} → {target}'
        if heading:
            assert heading in anchors(to.read_text(encoding='utf-8')), f'{page} → {target}'


def test_the_front_page_stays_short():
    text = (ROOT / 'README.md').read_text(encoding='utf-8')
    assert text.count('\n') <= MOST_LINES and len(text.split()) <= MOST_WORDS


def test_downloads_are_only_offered_as_the_latest_release():
    for page in PAGES:
        for target in targets((ROOT / page).read_text(encoding='utf-8')):
            if '/releases' in target and 'img.shields.io' not in target:
                assert target.endswith('/releases/latest'), f'{page} → {target}'


def test_the_guide_lists_every_page_of_the_app():
    from app import registry
    guide = anchors((ROOT / 'docs' / 'guide.md').read_text(encoding='utf-8'))
    for page in registry.discover():
        assert page.spec and anchors(f'## {page.spec.title}') <= guide, page.name
