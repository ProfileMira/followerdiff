"""Command line interface: ``followerdiff account|compare|list``."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from . import __version__
from .core import (
    Account,
    ParseError,
    ParsedList,
    compare,
    iso_utc,
    load_account,
    merge,
    parse_file,
)

_ABOUT = (
    "Work with Instagram's own data download offline: find who doesn't follow you "
    "back, your mutuals and fans, or compare any two username lists. Nothing is "
    "uploaded or sent anywhere."
)


_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


class OutputExistsError(Exception):
    """An output file exists and --force was not given."""


def _cell(value: str) -> str:
    # Usernames are validated (letters, digits, "." and "_"), so no cell can start
    # a spreadsheet formula. This guard keeps that true if the output changes.
    return "'" + value if value.startswith(_FORMULA_START) else value


def _check_writable(paths: Sequence[Path], force: bool) -> None:
    existing = [p for p in paths if p.exists()]
    if existing and not force:
        raise OutputExistsError(
            "{} already exists; use --force to overwrite".format(", ".join(str(p) for p in existing)))


def _write_csv(path: Path, header: Sequence[str], rows: Sequence[Sequence[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows([[_cell(v) for v in row] for row in rows])


def _print_list(title: str, usernames: List[str], limit: Optional[int]) -> None:
    print("\n{} ({}):".format(title, len(usernames)))
    shown = usernames if limit is None else usernames[:limit]
    for username in shown:
        print("  " + username)
    if limit is not None and len(usernames) > limit:
        print("  ... {} more (use --all or --csv)".format(len(usernames) - limit))


def _account(args: argparse.Namespace) -> int:
    account: Account = load_account(args.path)
    followers, following = account.followers, account.following
    print("Read {} follower file(s) and {} following file(s).".format(
        len(account.follower_files), len(account.following_files)))
    print("Followers: {}   Following: {}".format(len(followers), len(following)))
    print("Mutuals: {}   Not following you back: {}   Fans (you don't follow back): {}".format(
        len(account.mutuals), len(account.not_following_back), len(account.fans)))
    limit = None if args.all else 25
    if not args.quiet:
        _print_list("Not following you back", account.not_following_back, limit)
    if args.csv:
        out = Path(args.csv)
        segments = {
            "not_following_back.csv": (account.not_following_back, following),
            "mutuals.csv": (account.mutuals, following),
            "fans.csv": (account.fans, followers),
        }
        _check_writable([out / name for name in segments], args.force)
        for name, (usernames, source) in segments.items():
            _write_csv(
                out / name,
                ["username", "profile_url", "followed_at_utc"],
                [[u, "https://www.instagram.com/{}/".format(u), iso_utc(source.timestamps.get(u))]
                 for u in usernames],
            )
        print("\nWrote not_following_back.csv, mutuals.csv and fans.csv to {}".format(out))
    return 0


def _read_side(paths: List[str]) -> ParsedList:
    return merge([parse_file(p) for p in paths])


def _compare(args: argparse.Namespace) -> int:
    a, b = _read_side(args.a), _read_side(args.b)
    result = compare(a.usernames, b.usernames)
    print("List A: {} usernames ({} duplicates, {} skipped)".format(len(a), a.duplicates, a.skipped))
    print("List B: {} usernames ({} duplicates, {} skipped)".format(len(b), b.duplicates, b.skipped))
    print("In both: {} ({}% of A, {}% of B)".format(len(result.both), result.share_of_a, result.share_of_b))
    print("Only in A: {}   Only in B: {}".format(len(result.only_a), len(result.only_b)))
    if args.csv:
        _check_writable([Path(args.csv)], args.force)
        rows = ([[u, "yes", "yes", "both"] for u in result.both]
                + [[u, "yes", "no", "only_a"] for u in result.only_a]
                + [[u, "no", "yes", "only_b"] for u in result.only_b])
        _write_csv(Path(args.csv), ["username", "in_a", "in_b", "segment"], rows)
        print("Wrote {} rows to {}".format(len(rows), args.csv))
    return 0


def _list(args: argparse.Namespace) -> int:
    parsed = _read_side(args.files)
    if args.csv:
        _check_writable([Path(args.csv)], args.force)
        _write_csv(Path(args.csv), ["username", "followed_at_utc"],
                   [[u, iso_utc(parsed.timestamps.get(u))] for u in parsed.usernames])
        print("Wrote {} usernames to {} ({} duplicates, {} skipped)".format(
            len(parsed), args.csv, parsed.duplicates, parsed.skipped))
    else:
        for username in parsed.usernames:
            print(username)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="followerdiff", description=_ABOUT)
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    commands = parser.add_subparsers(dest="command", required=True)

    account = commands.add_parser(
        "account", help="your followers vs following, from Instagram's data download")
    account.add_argument("path", help="the downloaded ZIP or its unzipped folder")
    account.add_argument("--csv", metavar="DIR", help="write not_following_back.csv, mutuals.csv, fans.csv")
    account.add_argument("--all", action="store_true", help="print every username, not the first 25")
    account.add_argument("--quiet", action="store_true", help="print the counts only")
    account.add_argument("--force", action="store_true", help="overwrite existing CSV files")
    account.set_defaults(run=_account)

    comparison = commands.add_parser("compare", help="compare any two username lists")
    comparison.add_argument("--a", nargs="+", required=True, metavar="FILE", help="list A (one or more files)")
    comparison.add_argument("--b", nargs="+", required=True, metavar="FILE", help="list B (one or more files)")
    comparison.add_argument("--csv", metavar="FILE", help="write one CSV with every username and its segment")
    comparison.add_argument("--force", action="store_true", help="overwrite an existing CSV file")
    comparison.set_defaults(run=_compare)

    listing = commands.add_parser("list", help="normalise and de-duplicate one or more files")
    listing.add_argument("files", nargs="+", metavar="FILE")
    listing.add_argument("--csv", metavar="FILE", help="write username,followed_at_utc")
    listing.add_argument("--force", action="store_true", help="overwrite an existing CSV file")
    listing.set_defaults(run=_list)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.run(args))
    except (ParseError, OutputExistsError) as error:
        print("followerdiff: error: {}".format(error), file=sys.stderr)
        return 2
    except OSError as error:
        # strerror and the file name only: no traceback, no internal details.
        print("followerdiff: error: {}{}".format(
            error.strerror or "could not read or write a file",
            ": {}".format(error.filename) if error.filename else ""), file=sys.stderr)
        return 2
    except MemoryError:
        print("followerdiff: error: not enough memory for these files", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
