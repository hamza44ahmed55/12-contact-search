"""The command line.

    build   read a contacts file once and write the sorted index
    find    search it, by the start of a name or by any word in it
    near    the names either side of where this one sits in the list
    show    what is in the index, and what was skipped building it

Exit codes, so a script can tell these apart:
  0  found something
  1  nothing found
  2  the request itself was wrong (no such file, unreadable index, stale index)
"""

from __future__ import annotations

import argparse
import json
import sys

from contactsearch import formatting, index as indexing, search as searching
from contactsearch.index import ContactError


class CliError(Exception):
    """A problem the person can fix, printed without a traceback."""


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        raise CliError(message)


def build_parser() -> Parser:
    top = Parser(prog="contacts.py", description="Search a contact list without reading it line by line.")
    sub = top.add_subparsers(dest="command", parser_class=Parser)

    build = sub.add_parser("build", help="read a contacts file once and write the index")
    build.add_argument("--in", dest="source", required=True, help="the contacts CSV")
    build.add_argument("--index", default="contacts.index.json", help="where to write the index")
    build.add_argument("--lang", default="en", choices=["ar", "en"])
    build.add_argument("--json", action="store_true")

    find = sub.add_parser("find", help="search the index")
    find.add_argument("--index", required=True)
    find.add_argument("--q", required=True, help="what to search for")
    find.add_argument("--mode", default="word", choices=["prefix", "word"],
                      help="prefix: the name starts with it; word: any word starts with it")
    find.add_argument("--limit", type=int, default=20, help="how many answers to print, 0 for all")
    find.add_argument("--source", help="also check the index still matches this file")
    find.add_argument("--lang", default="en", choices=["ar", "en"])
    find.add_argument("--json", action="store_true")

    near = sub.add_parser("near", help="the names either side of where this one would sit")
    near.add_argument("--index", required=True)
    near.add_argument("--q", required=True)
    near.add_argument("--limit", type=int, default=5, help="how many neighbours each side, 0 for none")
    near.add_argument("--lang", default="en", choices=["ar", "en"])
    near.add_argument("--json", action="store_true")

    show = sub.add_parser("show", help="what is in the index")
    show.add_argument("--index", required=True)
    show.add_argument("--lang", default="en", choices=["ar", "en"])
    show.add_argument("--json", action="store_true")
    return top


def contact_payload(contact) -> dict:
    return {"name": contact.name, "phone": contact.phone, "email": contact.email}


def result_payload(result, index) -> dict:
    return {
        "query": result.query,
        "mode": result.mode,
        "count": len(result.matches),
        "matches": [dict(contact_payload(contact), position=position + 1)
                    for contact, position in zip(result.matches, result.positions)],
        "comparisons": result.counters.comparisons,
        "linear": result.counters.linear,
        "names_in_index": len(index),
    }


def cmd_build(args) -> int:
    index = indexing.index_from_file(args.source)
    indexing.save_index(index, args.index)
    if args.json:
        print(json.dumps({"index": args.index, "count": len(index), "words": len(index.words),
                          "skipped": [{"line": line, "reason": reason} for line, reason in index.skipped],
                          "source": index.source}, ensure_ascii=False, indent=1))
    else:
        print(formatting.index_text(index, args.lang))
        print(args.index)
    return 0 if index else 1


def _load(args):
    index = indexing.load_index(args.index)
    if getattr(args, "source", None):
        problem = indexing.stale_reason(index, args.source)
        if problem:
            raise indexing.ContactError(
                f"{args.index} is out of date: {problem}. Run build again.")
    return index


def cmd_find(args) -> int:
    index = _load(args)
    if args.mode == "prefix":
        result = searching.prefix(index, args.q, args.limit)
    else:
        result = searching.any_word(index, args.q, args.limit)
    if args.json:
        print(json.dumps(result_payload(result, index), ensure_ascii=False, indent=1))
    else:
        print(formatting.result_text(result, args.lang, index))
    return 0 if result.matches else 1


def cmd_near(args) -> int:
    index = _load(args)
    result = searching.near(index, args.q, args.limit)
    if args.json:
        print(json.dumps(result_payload(result, index), ensure_ascii=False, indent=1))
    else:
        print(formatting.result_text(result, args.lang, index))
    return 0 if result.matches else 1


def cmd_show(args) -> int:
    index = _load(args)
    if args.json:
        print(json.dumps({"count": len(index), "words": len(index.words), "source": index.source,
                          "skipped": [{"line": line, "reason": reason} for line, reason in index.skipped]},
                         ensure_ascii=False, indent=1))
    else:
        print(formatting.index_text(index, args.lang))
    return 0


HANDLERS = {"build": cmd_build, "find": cmd_find, "near": cmd_near, "show": cmd_show}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        if argv and argv[0] in ("-h", "--help", "help"):
            print("usage: contacts.py <command> [options]")
            print("  build --in contacts.csv [--index contacts.index.json]")
            print("  find  --index contacts.index.json --q ahmed [--mode prefix|word] [--limit 20]")
            print("  near  --index contacts.index.json --q ahmed")
            print("  show  --index contacts.index.json")
            print("exit: 0 found, 1 nothing found, 2 the request was wrong")
            return 0
        if not argv:
            raise CliError("no command given (use build, find, near or show)")
        if argv[0] not in HANDLERS:
            raise CliError(f"unknown command: {argv[0]} (use build, find, near or show)")
        args = build_parser().parse_args(argv)
        return HANDLERS[args.command](args)
    except CliError as error:
        message = str(error)
    except ContactError as error:
        message = str(error)
    except OSError as error:
        message = f"cannot read or write a file: {error.strerror or error}"
    except Exception as error:  # never show a traceback over somebody's address book
        message = f"unexpected error: {error}"
    print(f"error: {' '.join(message.split())}", file=sys.stderr)
    return 2
