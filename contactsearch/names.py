"""Turning a written name into something that can be ordered and compared.

Two people write the same Arabic name differently: أسماء and اسماء, رمضان and رمظان
are not the same, but أسماء and اسماﺀ are. A search that treats those as different
names is a search that misses people, so every name is reduced to one spelling
before anything is sorted or compared, and the name as it was written is kept for
showing.

The rules, in order:
  - Unicode is normalised, so a letter typed as a letter plus a mark becomes one code.
  - Arabic diacritics (the small marks above and below letters) and tatweel (the
    stretching line) are dropped: they change how a name looks, not who it is.
  - The alef forms أ إ آ ٱ all become ا, ى becomes ي, ة becomes ه, ؤ becomes و,
    ئ becomes ي. This is what a person means when they type a name quickly.
  - Latin letters are lowercased and their accents dropped, so José and Jose match.
  - Arabic-Indic digits become ordinary digits.
  - Punctuation and extra spaces collapse, so "Al  Sayed," and "al sayed" are one key.

The result is the sort key. Names are ordered by it, which puts Latin spellings
before Arabic ones and then follows the Arabic alphabet; that is a rule a person can
read off the list rather than guess.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# Arabic diacritics, the Quranic marks, and tatweel: none of them identify a person.
_DROP = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
_SPACES = re.compile(r"[\s\u00a0]+")
_PUNCT = re.compile(r"[^\w\u0600-\u06ff]+|_", re.UNICODE)

_UNIFY = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ٲ": "ا", "ٳ": "ا",
    "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه",
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
    "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
    "\u200c": "", "\u200d": "", "\u200e": "", "\u200f": "",
})


def _strip_latin_marks(text: str) -> str:
    """José -> jose, without touching Arabic letters."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize(name: str) -> str:
    """The one spelling used for ordering and for matching."""
    if not isinstance(name, str):
        raise TypeError("a name has to be text")
    text = unicodedata.normalize("NFKC", name)
    text = _DROP.sub("", text)
    text = text.translate(_UNIFY)
    text = _strip_latin_marks(text).casefold()
    text = _PUNCT.sub(" ", text)
    text = _SPACES.sub(" ", text).strip()
    return text


def words(name: str) -> list[str]:
    """The separate words of a name, normalised, for searching one of them."""
    key = normalize(name)
    return [word for word in key.split(" ") if word]


def sort_key(name: str) -> str:
    """What the index is ordered by."""
    return normalize(name)


@dataclass(frozen=True)
class Name:
    """A name as written, plus the key and the words that were derived from it."""

    written: str
    key: str = field(default="")
    parts: tuple[str, ...] = field(default=())

    @classmethod
    def of(cls, written: str) -> "Name":
        return cls(written, sort_key(written), tuple(words(written)))

    @property
    def is_empty(self) -> bool:
        return not self.key
