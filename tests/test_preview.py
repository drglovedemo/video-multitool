"""The pictures of the app in README.md: each one exists, none is left over, and one command makes them all."""
import re
from pathlib import Path

from design import preview

ROOT = Path(__file__).resolve().parent.parent


def test_readme_shows_every_picture_and_only_those_that_exist():
    shown = re.findall(r'!\[([^\]]*)\]\(docs/screenshots/([\w-]+\.png)\)', (ROOT / 'README.md').read_text(encoding='utf-8'))
    there = sorted(path.name for path in preview.FOLDER.iterdir() if not path.name.startswith('.'))
    assert sorted(name for _, name in shown) == there == sorted(f'{name}.png' for name in preview.PICTURES)
    assert all(words.strip() for words, _ in shown), 'a picture without a description'


def test_the_pictures_stay_small():
    assert sum(path.stat().st_size for path in preview.FOLDER.glob('*.png')) < 1_500_000
