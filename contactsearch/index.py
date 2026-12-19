"""The sorted copy of a contact list, and the file it is written to.

Building the index is the expensive half: every name is normalised once, the list is
ordered once, and an index of the words is built once. Everything after that is a
lookup, which is why the same file answers in a few comparisons instead of a few
thousand.

The index is only useful while it still describes the file it was built from, so it
carries the file's sha256. Change one name in the CSV and the index is stale: it is
refused rather than quietly returning answers about the old list.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
from dataclasses import dataclass, field

VERSION = 1
COLUMNS = ("name", "phone", "email")


class ContactError(ValueError):
    """A problem a person can fix, said in one sentence."""


@dataclass(frozen=True)
class Contact:
    """One person, as written, plus the key and words derived from their name."""

    name: str
    phone: str = ""
    email: str = ""
    key: str = ""
    parts: tuple[str, ...] = ()

    @classmethod
    def of(cls, name: str, phone: str = "", email: str = "") -> "Contact":
        from contactsearch.names import normalize, words as split

        return cls(name.strip(), phone.strip(), email.strip(), normalize(name), tuple(split(name)))


@dataclass
class Index:
    """The sorted list, the word lookup, and where it came from."""

    contacts: list[Contact] = field(default_factory=list)
    words: dict[str, list[int]] = field(default_factory=dict)
    word_keys: list[str] = field(default_factory=list)   # the words, sorted, for searching
    source: dict = field(default_factory=dict)
    skipped: list[tuple[int, str]] = field(default_factory=list)

    @property
    def keys(self) -> list[str]:
        return [contact.key for contact in self.contacts]

    def __len__(self) -> int:
        return len(self.contacts)


def source_digest(path: str) -> dict:
    """Size, mtime and sha256 of the file the index describes."""
    try:
        stat = os.stat(path)
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            for block in iter(lambda: handle.read(64 * 1024), b""):
                digest.update(block)
    except OSError as problem:
        raise ContactError(f"cannot read {path}: {problem.strerror or problem}") from None
    return {"path": os.path.abspath(path), "sha256": digest.hexdigest(),
            "size": stat.st_size, "mtime": int(stat.st_mtime)}


def read_contacts(path: str) -> tuple[list[Contact], list[tuple[int, str]]]:
    """Every usable row of a contacts CSV, plus the rows that were not usable.

    The header is optional. If the first non-empty row names its columns (name, phone,
    email in any order) it is read as a header; otherwise the first three columns are
    taken in that order. A row without a name is not an error, it is reported and
    skipped: an export with one broken line is still a usable export.
    """
    contacts: list[Contact] = []
    skipped: list[tuple[int, str]] = []
    try:
        with open(path, "rb") as raw:
            data = raw.read()
    except OSError as problem:
        raise ContactError(f"cannot read {path}: {problem.strerror or problem}") from None
    text = None
    for encoding in ("utf-8-sig", "cp1256"):
        # An Arabic contacts export from a Windows program is usually cp1256, and it
        # fails as utf-8 on its first Arabic letter. Trying the next encoding is the
        # difference between "this tool cannot read my file" and a list of names.
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None or "\x00" in text:
        # A NUL byte in the first screenful means a binary file, not a contacts list,
        # and cp1256 will happily "decode" one.
        raise ContactError(f"{path} is not text this tool can read (tried utf-8 and cp1256)")

    order = list(COLUMNS)
    seen_row = 0
    rows = csv.reader(io.StringIO(text))
    while True:
        try:
            row = next(rows)
        except StopIteration:
            break
        except csv.Error as problem:
            raise ContactError(f"{path} is not a CSV this tool can read: {problem}") from None
        number = rows.line_num
        cells = [cell.strip() for cell in row]
        if not any(cells):
            continue
        seen_row += 1
        if seen_row == 1 and any(cell.casefold() in COLUMNS for cell in cells):
            order = [cell.casefold() if cell.casefold() in COLUMNS else "skip" for cell in cells]
            if "name" not in order:
                raise ContactError(f"{path} has a header with no name column")
            continue
        values = {"name": "", "phone": "", "email": ""}
        for position, cell in enumerate(cells):
            if position < len(order) and order[position] in values:
                values[order[position]] = cell
        if not values["name"]:
            skipped.append((number, "the row has no name"))
            continue
        contact = Contact.of(values["name"], values["phone"], values["email"])
        if not contact.key:
            skipped.append((number, "the name is only punctuation"))
            continue
        contacts.append(contact)
    return contacts, skipped


def build_index(contacts: list[Contact], source: dict | None = None,
                skipped: list[tuple[int, str]] | None = None) -> Index:
    """Sort the list once and build the word lookup from the sorted positions.

    Ties are broken by the name as written and then by phone, so the same file always
    produces the same order and the same answers.
    """
    ordered = sorted(contacts, key=lambda contact: (contact.key, contact.name, contact.phone))
    lookup: dict[str, list[int]] = {}
    for position, contact in enumerate(ordered):
        for word in contact.parts:
            lookup.setdefault(word, []).append(position)
    return Index(contacts=ordered, words=lookup, word_keys=sorted(lookup),
                 source=source or {}, skipped=list(skipped or []))


def index_from_file(path: str) -> Index:
    contacts, skipped = read_contacts(path)
    return build_index(contacts, source_digest(path), skipped)


def as_json(index: Index) -> dict:
    return {
        "version": VERSION,
        "source": index.source,
        "count": len(index),
        "entries": [{"name": c.name, "phone": c.phone, "email": c.email,
                     "key": c.key, "parts": list(c.parts)} for c in index.contacts],
        "skipped": [{"line": line, "reason": reason} for line, reason in index.skipped],
    }


def save_index(index: Index, path: str) -> None:
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(as_json(index), handle, ensure_ascii=False, indent=1)
            handle.write("\n")
    except OSError as problem:
        raise ContactError(f"cannot write {path}: {problem.strerror or problem}") from None


def load_index(path: str) -> Index:
    """Read an index back, checking its shape rather than trusting the file."""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as problem:
        raise ContactError(f"cannot read {path}: {problem.strerror or problem}") from None
    except json.JSONDecodeError:
        raise ContactError(f"{path} is not an index file") from None
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise ContactError(f"{path} was written by a different version of this tool")
    entries = data.get("entries")
    if not isinstance(entries, list):
        raise ContactError(f"{path} is not an index file")
    contacts: list[Contact] = []
    for entry in entries:
        try:
            name = str(entry["name"])
            key = str(entry.get("key") or Contact.of(name).key)
            parts = entry.get("parts")
            parts = tuple(str(part) for part in parts) if isinstance(parts, list) else Contact.of(name).parts
        except (KeyError, TypeError, ValueError):
            raise ContactError(f"{path} has an entry that is not a contact") from None
        if not key:
            raise ContactError(f"{path} has a contact with no usable name")
        contacts.append(Contact(name, str(entry.get("phone", "")), str(entry.get("email", "")), key, parts))
    index = build_index(contacts, data.get("source") if isinstance(data.get("source"), dict) else {},
                        [(int(item.get("line", 0)), str(item.get("reason", "")))
                         for item in data.get("skipped", []) if isinstance(item, dict)])
    return index


def stale_reason(index: Index, path: str) -> str | None:
    """None when the index still describes the file, or why it does not."""
    if not index.source:
        return "it does not say which file it was built from"
    current = source_digest(path)
    if index.source.get("sha256") != current["sha256"]:
        return "the file changed since the index was built"
    return None
