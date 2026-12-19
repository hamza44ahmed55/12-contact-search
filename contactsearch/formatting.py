"""The lines a person reads: the answer, and what it cost to find."""

from __future__ import annotations

from contactsearch.index import Index
from contactsearch.search import Result

LABELS = {
    "ar": {
        "searching": "بندور على", "found": "لقينا", "nothing": "مفيش حد بالاسم ده.",
        "comparisons": "مقارنات", "instead_of": "بدل", "list": "الاسم في القايمة",
        "linear": "لو قارنّا بكل اسم في القايمة",
        "index": "الفهرس", "contacts": "أسماء", "words": "كلمات", "built": "اتبنى من",
        "skipped": "سطور اتخطيناها", "line": "السطر", "reason": "السبب",
        "stale": "الفهرس قديم", "prefix": "بيبدأ بـ", "word": "كلمة", "near": "قريب من",
        "phone": "تليفون", "email": "بريد", "position": "ترتيبه",
    },
    "en": {
        "searching": "Searching for", "found": "Found", "nothing": "Nobody by that name.",
        "comparisons": "comparisons", "instead_of": "instead of", "list": "position in the list",
        "linear": "reading every name",
        "index": "Index", "contacts": "names", "words": "words", "built": "built from",
        "skipped": "Rows skipped", "line": "line", "reason": "reason",
        "stale": "The index is stale", "prefix": "starts with", "word": "word", "near": "near",
        "phone": "phone", "email": "email", "position": "position",
    },
}


def label(lang: str, key: str) -> str:
    return LABELS.get(lang, LABELS["en"]).get(key, key)


def result_text(result: Result, lang: str = "en", index: Index | None = None) -> str:
    lines = [f"{label(lang, 'searching')} \"{result.query}\" ({label(lang, result.mode)})"]
    if not result.matches:
        lines.append(label(lang, "nothing"))
    else:
        lines.append(f"{label(lang, 'found')}: {len(result.matches)}")
        for contact, position in zip(result.matches, result.positions):
            where = f"   [{label(lang, 'position')} {position + 1}]" if index else ""
            contact_line = f"  {contact.name}"
            if contact.phone:
                contact_line += f"  {contact.phone}"
            if contact.email:
                contact_line += f"  {contact.email}"
            lines.append(contact_line + where)
    counters = result.counters
    lines.append(f"{label(lang, 'comparisons')}: {counters.comparisons}   "
                 f"{label(lang, 'instead_of')}: {counters.linear} "
                 f"({label(lang, 'linear')})")
    return "\n".join(lines)


def index_text(index: Index, lang: str = "en") -> str:
    lines = [f"{label(lang, 'index')}: {len(index)} {label(lang, 'contacts')}   "
             f"{len(index.words)} {label(lang, 'words')}"]
    source = index.source.get("path")
    if source:
        lines.append(f"{label(lang, 'built')}: {source}")
    if index.skipped:
        lines.append(f"{label(lang, 'skipped')}: {len(index.skipped)}")
        for number, reason in index.skipped[:10]:
            lines.append(f"  {label(lang, 'line')} {number}: {reason}")
        if len(index.skipped) > 10:
            lines.append(f"  ... and {len(index.skipped) - 10} more")
    return "\n".join(lines)
