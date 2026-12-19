#!/usr/bin/env python3
"""Search a contact list without reading it line by line. Run: python3 contacts.py --help"""

import sys

from contactsearch.cli import main

if __name__ == "__main__":
    sys.exit(main())
