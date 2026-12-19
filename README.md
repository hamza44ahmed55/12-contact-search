# بحث الأسماء · Contact search

A phone exported 5,000 contacts, and searching it by reading every name takes about a
second per keystroke: the list is walked from the top, every time, and the walking is
the slow part, not the answer. Nobody notices until the list is big enough to matter,
and by then it is the thing they do twenty times a day.

**The idea:** sort the names once, then look in the middle and throw away the half
that cannot contain the answer, over and over. That is binary search, and it is what
makes a phone's contact search answer before you finish typing: about 8 to 13
comparisons for five thousand names instead of five thousand. The sorting is the cost
you pay once; the searching is what you do all day.

Live page: https://hamza44ahmed55.github.io/12-contact-search/

## What it does

```bash
python3 contacts.py build --in ~/contacts.csv --index contacts.index.json
python3 contacts.py find  --index contacts.index.json --q "ahmed"
```

```
Searching for "ahmed" (word)
Found: 3
  Hamza Ahmed  0100000080  person80@example.test   [position 134]
  Adel Ahmed  0100000396  person396@example.test   [position 1]
  Ahmed Ahmed  0100000167  person167@example.test   [position 16]
comparisons: 8   instead of: 400 (reading every name)
```

The last line is the point of the project: it prints what the search actually cost
next to what reading the whole list would have cost, so the claim can be checked
rather than believed. The `position` is where the name sits in the sorted list, which
is also how the answer was found.

- `--mode word` (the default) matches any word in the name, so typing "ahmed hamza"
  finds the person saved as "Hamza Ahmed", with the names that match more of the
  words first.
- `--mode prefix` matches only the start of the name, which is what a search box does
  when you type the first letters.
- `near` shows the names either side of where a name would sit, which is how a
  mistyped name still leads to the right one:

```bash
python3 contacts.py near --index contacts.index.json --q "Hamza Fahmi"
```

## The order is the hard part

Sorting names in Arabic is not sorting bytes. Two people write the same name
differently, and a search that treats those spellings as different people is a search
that loses contacts. Every name is reduced to one key before anything is sorted or
compared:

- the alef forms `أ إ آ ٱ` are one letter, `ى` is `ي`, `ة` is `ه`, `ؤ` is `و`, `ئ` is `ي`
- the small marks and the stretching line (tatweel) are dropped: they change how a
  name looks, not who it is
- Latin names lose their case and their accents, so `José` and `Jose` are one person
- Arabic-Indic digits become ordinary digits, punctuation and extra spaces collapse

The name as it was written is kept and shown; only the key is normalised. Names are
ordered by that key, which puts Latin spellings before Arabic ones and then follows
the Arabic alphabet, so the order is a rule you can read off the list.

## The index is checked, not trusted

`build` writes the sorted list and the word lookup to a JSON file, together with the
sha256 of the contacts file it came from. `find --source contacts.csv` compares that
hash before answering, and refuses with a sentence if the file changed since the index
was built: an index that describes an old list gives confident wrong answers, which is
worse than no answer. The index is read back with its shape checked, so a truncated or
hand-edited file is reported rather than half-used.

A row with no name is skipped and named by line number rather than failing the whole
import, because an export with one broken line is still a usable export. A file that
starts with a byte-order mark is read correctly, a blank line before the header does
not hide it, and the header can name its columns in any order, or be missing entirely.

An Arabic contacts file saved by a Windows program is usually cp1256, which fails as
utf-8 on its first Arabic letter, so the file is tried as utf-8 and then as cp1256. A
binary file is refused with a sentence rather than half-read as mojibake.

Exit codes, so a script can tell the cases apart:

| code | meaning |
| ---- | ------- |
| 0 | found something |
| 1 | nothing found |
| 2 | the request was wrong: no such file, unreadable index, stale index |

## The page

`docs/index.html` does the same thing in the browser, in Arabic right to left by
default with an English toggle. It carries 600 invented names so it works with no
file at all, and you can load your own CSV: it is read in the tab, never uploaded, and
nothing is written anywhere. The page's own CSV reader keeps a quoted name with a comma
in it together, reads a header in any column order, and refuses a file with no name
column with a sentence instead of a guess. Type in the box and the answer appears with the two
numbers that matter, how many comparisons it took and how many names are in the list.
Searching for a name that is not there shows the names next to where it would be.

## Tests

```bash
python3 -m unittest discover -s tests -p 'test_*.py'   # names, index, search, CLI
node tests/test_search_js.js                           # the browser copy on the same cases
```

The tests build their own lists, so they cover the cases that actually break a search:
every alef form of the same name, a name with the marks on it, a name written with a
different letter form, a Latin name with an accent, punctuation and extra spaces, a
header in a different column order, a row with no name, a byte-order mark, a blank
line before the header, a file in the Windows Arabic encoding, a binary file, a quoted
name with a comma in it, a doubled quote, a header with no name column, an index from
another version, an index whose file changed underneath it, a prefix at the very end of
the list, a search for nothing, a name that appears twice, and an empty list.

53 Python tests and 30 browser checks.

MIT licensed.

---

المشروع 12 من 100 · Project 12 of 100
