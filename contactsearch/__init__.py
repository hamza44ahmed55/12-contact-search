"""Searching a contact list without reading it line by line.

Sorting the names once is the whole trick: after that, a search is a handful of
comparisons in the middle of the list rather than a walk past every name. The two
hard parts are not the search itself, they are the order (Arabic and English names
have to sort the way a person expects) and keeping the sorted copy honest when the
file underneath it changes.
"""

from contactsearch.names import Name, normalize, sort_key, words
from contactsearch.index import Contact, Index, build_index, load_index, save_index, source_digest
from contactsearch.search import Counters, Result, any_word, near, prefix

__all__ = ["Name", "normalize", "sort_key", "words",
           "Contact", "Index", "build_index", "load_index", "save_index", "source_digest",
           "Counters", "Result", "any_word", "near", "prefix"]
