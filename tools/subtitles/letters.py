"""Which old encoding a text file is probably in. No Qt.

Files without a mark that are not UTF-8 come from older computers, and nothing in them says which alphabet they use. Every
likely encoding is tried; the one whose letters look most like a language wins. It is a guess, and the page says so."""
from __future__ import annotations

import codecs
import re

# In the order of the menu. The names are Python's.
ENCODINGS = ('utf-8', 'cp1252', 'cp1250', 'cp1251', 'cp1253', 'cp1254', 'cp1255', 'cp1256', 'cp874', 'cp932', 'gb18030', 'big5', 'cp949')
_MARKS = ((codecs.BOM_UTF8, 'utf-8-sig'), (codecs.BOM_UTF32_LE, 'utf-32'), (codecs.BOM_UTF32_BE, 'utf-32'),
          (codecs.BOM_UTF16_LE, 'utf-16'), (codecs.BOM_UTF16_BE, 'utf-16'))
_ENOUGH = 200_000               # bytes looked at


def decode(data: bytes, encoding: str | None = None) -> tuple[str, str, bool]:
    """(the text, its encoding, whether that is a guess)."""
    for mark, name in _MARKS:
        if data.startswith(mark):
            return data.decode(name, 'replace'), name.removesuffix('-sig'), False
    if encoding:
        return data.decode(encoding, 'replace'), encoding, False
    if b'\0' in data[:2000]:                        # UTF-16 without its mark: every other byte of plain letters is 0
        name = 'utf-16-le' if data[1:400:2].count(0) >= data[0:400:2].count(0) else 'utf-16-be'
        return data.decode(name, 'replace'), name, True
    try:
        return data.decode('utf-8'), 'utf-8', False
    except UnicodeDecodeError as error:
        if error.start > len(data) - 4 and error.reason.startswith('unexpected end'):       # cut off in a letter
            return data.decode('utf-8', 'ignore'), 'utf-8', False
    name = likely(data)
    return data.decode(name, 'replace'), name, True


def likely(data: bytes) -> str:
    # Only words with foreign letters say anything: marks, times and plain English are the same in all of them.
    words = b' '.join(re.findall(rb'[^\s\d<>,.:]*[\x80-\xff][^\s\d<>,.:]*', data[:_ENOUGH]))
    best = max((_score(words, name), -place, name) for place, name in enumerate(ENCODINGS[1:]))
    return best[2]


_LATIN = ('cp1252', 'cp1250', 'cp1254')
# The letters of each alphabet that make up most of real text. Everything else in it counts a little.
_COMMON = {
    'cp1252': 'áéíóúñüäößàèìòùâêîôûçãõåæøÁÉÍÓÚÑÜÄÖÀÈÊÇÃÕÅÆØ¿¡«»’‘“”–—…°ëïœ♪',
    'cp1250': 'ąćęłńóśźżčďěňřšťůžáéíúýőűăâîșțşţđĄĆĘŁŃÓŚŹŻČĎĚŇŘŠŤŮŽÁÉÍÚÝŐŰÖÜöü„”“’–…«»äôľĺŕ',
    'cp1251': 'оеаинтсрвлкмдпуяызбгчйхжюшцщэфъёіїєґОЕАИНТСРВЛКМДПУЯЗБГЧЙХЖЮШЭФІЇЄ«»–—…“”',
    'cp1253': 'αεοιντσρπκμλυςηδγχθφωβξζψάέήίόύώΑΕΟΙΝΤΣΡΠΚΜΛΥΗΔΓΧΘΦΩΒΆΈΉΊΌΎΏ«»–…’',
    'cp1254': 'ıişğçöüâîİŞĞÇÖÜ’“”–…',
    'cp1255': 'יוהלאמרתשבנדחקכעםפגטזסןצךףץ“”–…׳״',
    'cp1256': 'اليونمرتبهةعدسكفقحجشصطخزذضثظغأإآىئؤء،؟',
    'cp874': 'าเนรอกมงยลดทตสวปคหบไแพขใชจผถซศโธภษฉญณฟฝฐฮำะัิีึืุู่้๊๋็์ๆฯ“”…',
}


def _score(words: bytes, name: str) -> float:
    try:
        text = words.decode(name)
    except UnicodeDecodeError:
        return -1.0
    foreign = [letter for letter in text if ord(letter) > 127]
    if not foreign:
        return -1.0
    if name in _COMMON:
        common = _COMMON[name]
        score = sum(1.0 if letter in common else 0.2 if letter.isalpha() else -0.5 for letter in foreign) / len(foreign)
        # A small letter followed by a big one happens only in the wrong alphabet.
        turns = sum(a.islower() and b.isupper() for a, b in zip(text, text[1:]))
        return score - 3 * turns / len(text) - _mixed(text, name in _LATIN) - _unlikely(text, name)
    return _asian(foreign, name) - _mixed(text, False)


def _mixed(text: str, latin: bool) -> float:
    """How many words speak against this alphabet: ``señor`` read as Cyrillic mixes it with Latin letters, and a Russian
    word read as Latin has no plain letter at all."""
    words = [word for word in re.findall(r'[^\W\d_]+', text) if len(word) > 1 and any(ord(letter) > 127 for letter in word)]
    return 1.5 * sum(any(letter.isascii() for letter in word) != latin for word in words) / max(1, len(words))


def _unlikely(text: str, name: str) -> float:
    """Small signs that tell neighbours apart, whose letters stand in the same places."""
    small = text.lower()
    if name == 'cp1254':                # Western, but for six letters
        return 0.0 if set('ığş') & set(small) else 0.02
    if name == 'cp1252':                # Hungarian has long ő and ű in these places, next to ö and ü
        return 0.1 if set('õû') & set(small) and set('öü') & set(small) and not set('ãêçè') & set(small) else 0.0
    if name == 'cp1250':                # Portuguese "ão", "õe"
        return 0.2 if re.search('ăo|őe', small) else 0.0
    if name == 'cp1251':                # Hebrew has its letters where these are, but fewer in the places of the vowels
        letters = [letter for letter in small if 'а' <= letter <= 'я']
        return 0.1 if sum(letter in 'оеаиуыэюя' for letter in letters) < 0.36 * len(letters) else 0.0
    return 0.0


def _asian(foreign: list[str], name: str) -> float:
    def share(*ranges):
        return sum(any(first <= letter <= last for first, last in ranges) for letter in foreign) / len(foreign)
    kana, hangul = share(('\u3041', '\u30ff')), share(('\uac00', '\ud7a3'))
    chinese = share(('\u4e00', '\u9fff'))
    marks = share(('\u3000', '\u3020'), ('\uff01', '\uff5e'), ('\u2010', '\u2026'))
    odd = 1 - kana - hangul - chinese - marks               # half-width kana, rare signs: a wrong guess
    if name == 'cp932':
        return 0.9 * (chinese + marks) + kana * 1.6 - 2 * odd - (0.6 if kana < 0.1 else 0)
    if name == 'cp949':
        return hangul * 1.2 + 0.5 * marks - 2 * odd - chinese
    common = sum(letter in _CHINESE[name] for letter in foreign) / len(foreign)
    return 0.45 * chinese + 0.6 * marks + 3 * common - 2 * odd - kana - hangul


_CHINESE = {
    'gb18030': '的一是不了在人有我他这个们中来上大为和国地到以说时要就出会可也你对生能而子那得于着下自之年过发后作里么没吗啊吧谁什知道怎',
    'big5': '的一是不了在人有我他這個們中來上大為和國地到以說時要就出會可也你對生能而子那得於著下自之年過發後作裡麼沒嗎啊吧誰什知道怎'}
