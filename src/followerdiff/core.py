"""Parsing and comparison for Instagram's own "Download your information" files.

Everything here is pure Python standard library and works offline. Nothing is
sent anywhere: the functions read files you already have and return lists.

Supported inputs (all reduced to lower-case Instagram usernames):

* JSON from Instagram's data download:
  ``followers_1.json`` (and ``followers_2.json``, ``followers_3.json``...), a
  top-level list of ``{"string_list_data": [{"href", "value", "timestamp"}]}``;
  ``following.json``, an object ``{"relationships_following": [...]}`` whose
  entries carry the username in ``string_list_data[0].value`` (older exports)
  or in ``title`` (exports from 2025 on, where ``value`` is gone).
  Other wrappers with the same entry shape are read too.
* HTML from Instagram's data download (``followers_1.html``,
  ``following.html``): every profile is a link to instagram.com.
* CSV with a ``username`` column (or the first column), and plain text with one
  username or profile URL per line.

Input files are treated as untrusted data. They are only read, never executed or
extracted to disk, and reads are capped (see ``MAX_FILE_BYTES`` and
``MAX_TOTAL_BYTES``) so a damaged or hostile file cannot exhaust memory.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import struct
import zipfile
import zlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple, Union

__all__ = [
    "ParsedList",
    "Comparison",
    "Account",
    "normalize_username",
    "parse_json",
    "parse_html",
    "parse_csv",
    "parse_text",
    "parse_file",
    "merge",
    "compare",
    "load_account",
    "ParseError",
    "MAX_FILE_BYTES",
    "MAX_TOTAL_BYTES",
    "MAX_ZIP_ENTRIES",
]

#: Largest single file (or ZIP member) read, in bytes. Instagram's follower files
#: are far smaller; this only stops runaway input such as a ZIP bomb.
MAX_FILE_BYTES = 256 * 1024 * 1024
#: Largest total read from one data download (all follower and following files).
MAX_TOTAL_BYTES = 512 * 1024 * 1024
#: Most entries a ZIP may declare. Python's zipfile loads the whole central
#: directory into memory when it opens an archive, so it is checked first.
MAX_ZIP_ENTRIES = 200_000
#: Largest central directory accepted, in bytes (the real bound on that memory).
MAX_ZIP_DIRECTORY_BYTES = 32 * 1024 * 1024
_CHUNK = 1024 * 1024

#: Instagram's username rule: letters, digits, "." and "_", up to 30 characters.
_USERNAME = re.compile(r"^[a-z0-9._]{1,30}$")

#: Words copied along with usernames when selecting a list on instagram.com.
_UI_WORDS = frozenset(
    {
        "follow",
        "following",
        "followers",
        "remove",
        "message",
        "requested",
        "verified",
        "username",
        "user",
        "handle",
    }
)

#: instagram.com paths that are never a profile.
_RESERVED_PATHS = frozenset(
    {"accounts", "p", "reel", "reels", "explore", "stories", "direct", "about",
     "legal", "developer", "_u", "tv"}
)

_PROFILE_URL = re.compile(r"instagram\.com/(?:_u/)?([^/?#\s\"']+)", re.IGNORECASE)
_HTML_LINK = re.compile(
    r"href=[\"'](https?://(?:www\.)?instagram\.com/[^\"']+)[\"']", re.IGNORECASE
)
_HEADER_NAMES = ("username", "user name", "user_name", "handle", "instagram username")
_FOLLOWERS_FILE = re.compile(r"(?:^|/)followers(?:_\d+)?\.(json|html)$", re.IGNORECASE)
_FOLLOWING_FILE = re.compile(r"(?:^|/)following\.(json|html)$", re.IGNORECASE)

PathLike = Union[str, Path]


class ParseError(ValueError):
    """A file could not be read as any supported format."""


@dataclass
class ParsedList:
    """Unique usernames in the order first seen, plus what was dropped."""

    usernames: List[str] = field(default_factory=list)
    #: Unix timestamp (seconds, UTC) per username, when the file carries one.
    timestamps: Dict[str, int] = field(default_factory=dict)
    #: Entries that were not a valid username (display names, UI words, blanks).
    skipped: int = 0
    #: Repeated usernames removed.
    duplicates: int = 0
    #: What the input was read as: "json", "html", "csv" or "text".
    source: str = "text"

    def __len__(self) -> int:
        return len(self.usernames)


@dataclass
class Comparison:
    """Set comparison of two lists, each part keeping its list's order."""

    both: List[str]
    only_a: List[str]
    only_b: List[str]

    @property
    def share_of_a(self) -> float:
        """Share of list A that is also in list B, 0-100, one decimal."""
        total = len(self.both) + len(self.only_a)
        return 0.0 if total == 0 else round(len(self.both) * 100 / total, 1)

    @property
    def share_of_b(self) -> float:
        """Share of list B that is also in list A, 0-100, one decimal."""
        total = len(self.both) + len(self.only_b)
        return 0.0 if total == 0 else round(len(self.both) * 100 / total, 1)


@dataclass
class Account:
    """Your own account, read from a data download."""

    followers: ParsedList
    following: ParsedList
    follower_files: List[str]
    following_files: List[str]

    @property
    def mutuals(self) -> List[str]:
        """You follow them and they follow you."""
        return compare(self.following.usernames, self.followers.usernames).both

    @property
    def not_following_back(self) -> List[str]:
        """You follow them; they do not follow you."""
        return compare(self.following.usernames, self.followers.usernames).only_a

    @property
    def fans(self) -> List[str]:
        """They follow you; you do not follow them."""
        return compare(self.following.usernames, self.followers.usernames).only_b


def normalize_username(raw: object) -> Optional[str]:
    """Return one lower-case username from "@Name", a profile URL or "name".

    Returns ``None`` for anything that is not a valid Instagram username.
    """
    if not isinstance(raw, str):
        return None
    value = raw.strip().strip("\"'“”")
    # Usernames are ASCII. Rejecting anything else first also stops look-alike
    # characters (e.g. the Kelvin sign) from lower-casing into a real username.
    if not value or not value.isascii():
        return None
    match = _PROFILE_URL.search(value)
    if match:
        value = match.group(1)
        if value.lower() in _RESERVED_PATHS:
            return None
    value = value.lstrip("@").rstrip("/").lower()
    if not _USERNAME.match(value) or value in _UI_WORDS:
        return None
    return value


def _collect(
    candidates: Iterable[Tuple[object, Optional[int]]], source: str
) -> ParsedList:
    result = ParsedList(source=source)
    seen = set()
    for raw, timestamp in candidates:
        username = normalize_username(raw)
        if username is None:
            if isinstance(raw, str) and raw.strip():
                result.skipped += 1
            continue
        if username in seen:
            result.duplicates += 1
            continue
        seen.add(username)
        result.usernames.append(username)
        if isinstance(timestamp, int) and timestamp > 0:
            result.timestamps[username] = timestamp
    return result


def parse_json(text: str) -> ParsedList:
    """Instagram's JSON download, or any JSON with ``username`` fields."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise ParseError("not valid JSON: {}".format(error)) from None
    except RecursionError:
        raise ParseError("JSON is nested too deeply to be a data download") from None
    found: List[Tuple[object, Optional[int]]] = []

    # Iterative walk (no recursion limit), keeping document order.
    stack: List[object] = [data]
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(reversed(node))
            continue
        if not isinstance(node, dict):
            continue
        entries = node.get("string_list_data")
        if isinstance(entries, list):
            first = entries[0] if entries and isinstance(entries[0], dict) else {}
            candidate = first.get("value") or node.get("title") or first.get("href") or ""
            timestamp = first.get("timestamp")
            found.append((candidate, timestamp if isinstance(timestamp, int) else None))
            continue
        if isinstance(node.get("username"), str):
            found.append((node["username"], None))
            continue
        stack.extend(reversed(list(node.values())))

    return _collect(found, "json")


def parse_html(text: str) -> ParsedList:
    """Instagram's HTML download: every profile is a link to instagram.com."""
    return _collect(((m.group(1), None) for m in _HTML_LINK.finditer(text)), "html")


def parse_csv(text: str) -> ParsedList:
    """CSV with a ``username`` column (searched in the first 5 rows), else column 1."""
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    try:
        rows = [row for row in csv.reader(io.StringIO(text), dialect) if any(c.strip() for c in row)]
    except csv.Error as error:
        raise ParseError("not a readable CSV file: {}".format(error)) from None
    header_row, column = -1, -1
    for index, row in enumerate(rows[:5]):
        lowered = [cell.strip().lower() for cell in row]
        for name in _HEADER_NAMES:
            if name in lowered:
                header_row, column = index, lowered.index(name)
                break
        if column >= 0:
            break
    body = rows[header_row + 1:] if column >= 0 else rows
    index = max(column, 0)
    return _collect(((row[index] if index < len(row) else "", None) for row in body), "csv")


def parse_text(text: str) -> ParsedList:
    """One username or profile URL per line (commas, semicolons, tabs also split).

    Spaces do not split: "Sample Person" is a display name and is skipped.
    """
    return _collect(((part, None) for part in re.split(r"[\r\n,;\t]+", text)), "text")


def _parse_named(name: str, text: str) -> ParsedList:
    lower = name.lower()
    if lower.endswith(".json"):
        return parse_json(text)
    if lower.endswith((".html", ".htm")):
        return parse_html(text)
    if lower.endswith((".csv", ".tsv")):
        return parse_csv(text)
    return parse_text(text)


def _display(name: object) -> str:
    """A file name safe to print: no control characters, bounded length."""
    text = "".join(c if c.isprintable() else "?" for c in str(name))
    return text if len(text) <= 200 else text[:197] + "..."


def _decode(data: bytes, name: str) -> str:
    for encoding in ("utf-8-sig", "utf-16"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ParseError("{}: not a UTF-8 or UTF-16 text file".format(_display(name)))


def _read_capped(handle: "io.BufferedIOBase", name: str, limit: int) -> bytes:
    """Read at most ``limit`` bytes, whatever the file or ZIP header claims."""
    parts: List[bytes] = []
    size = 0
    while True:
        chunk = handle.read(_CHUNK)
        if not chunk:
            return b"".join(parts)
        size += len(chunk)
        if size > limit:
            raise ParseError(
                "{}: larger than {} MB, which is not a follower file".format(
                    _display(name), limit // (1024 * 1024)))
        parts.append(chunk)


def parse_file(path: PathLike, max_bytes: int = MAX_FILE_BYTES) -> ParsedList:
    """Read one file, choosing the parser by its extension."""
    path = Path(path)
    with path.open("rb") as handle:
        data = _read_capped(handle, path.name, max_bytes)
    return _parse_named(path.name, _decode(data, path.name))


def merge(lists: Sequence[ParsedList]) -> ParsedList:
    """Several parsed files as one list (followers_1.json + followers_2.json...)."""
    if not lists:
        return ParsedList()
    if len(lists) == 1:
        return lists[0]
    pairs: List[Tuple[object, Optional[int]]] = []
    for parsed in lists:
        pairs.extend((u, parsed.timestamps.get(u)) for u in parsed.usernames)
    merged = _collect(pairs, lists[0].source)
    merged.skipped = sum(p.skipped for p in lists)
    merged.duplicates += sum(p.duplicates for p in lists)
    return merged


def compare(a: Sequence[str], b: Sequence[str]) -> Comparison:
    """Usernames in both lists, only in A, and only in B."""
    set_a, set_b = set(a), set(b)
    return Comparison(
        both=[u for u in a if u in set_b],
        only_a=[u for u in a if u not in set_b],
        only_b=[u for u in b if u not in set_a],
    )


def _file_order(name: str) -> Tuple[int, str]:
    number = re.search(r"_(\d+)\.\w+$", name)
    return (int(number.group(1)) if number else 0, name)


def _zip_directory_size(path: Path) -> Optional[Tuple[int, int]]:
    """(entries, central directory bytes) from the end-of-central-directory record.

    Reads only the end of the file, ZIP64 aware. ``None`` when no record is found
    (zipfile then reports the archive as damaged).
    """
    with path.open("rb") as handle:
        handle.seek(0, io.SEEK_END)
        size = handle.tell()
        tail_length = min(size, 65535 + 22)
        handle.seek(size - tail_length)
        tail = handle.read(tail_length)
        pos = tail.rfind(b"PK\x05\x06")
        if pos < 0 or pos + 22 > len(tail):
            return None
        entries, directory = struct.unpack("<HI", tail[pos + 10:pos + 16])
        if (entries == 0xFFFF or directory == 0xFFFFFFFF) and pos >= 20 \
                and tail[pos - 20:pos - 16] == b"PK\x06\x07":
            (record_offset,) = struct.unpack("<Q", tail[pos - 12:pos - 4])
            if 0 <= record_offset <= size - 56:
                handle.seek(record_offset)
                record = handle.read(56)
                if record[:4] == b"PK\x06\x06":
                    entries, directory = struct.unpack("<QQ", record[32:48])
        return entries, directory


def _inside(candidate: Path, root: Path) -> bool:
    try:
        return os.path.commonpath([str(candidate), str(root)]) == str(root)
    except ValueError:  # different drives
        return False


def _walk_files(root: Path) -> Iterable[Path]:
    """Regular files under ``root`` without leaving it.

    Symbolic links are skipped. Directory junctions and anything else that
    resolves outside ``root`` are skipped, and each real directory is visited
    once, so link loops cannot make the walk run forever.
    """
    real_root = root.resolve()
    seen = set()
    stack = [root]
    while stack:
        current = stack.pop()
        real = current.resolve()
        if real in seen or not _inside(real, real_root):
            continue
        seen.add(real)
        with os.scandir(current) as entries:
            for entry in entries:
                if entry.is_symlink():
                    continue
                item = Path(entry.path)
                if entry.is_dir(follow_symlinks=False):
                    stack.append(item)
                elif entry.is_file(follow_symlinks=False) and _inside(item.resolve(), real_root):
                    yield item


def load_account(
    path: PathLike,
    max_file_bytes: int = MAX_FILE_BYTES,
    max_total_bytes: int = MAX_TOTAL_BYTES,
    max_zip_entries: int = MAX_ZIP_ENTRIES,
) -> Account:
    """Your followers and following from a data download.

    ``path`` may be the downloaded ZIP, the unzipped folder, or any folder that
    contains ``followers_1.json`` (or ``.html``) and ``following.json``. JSON is
    preferred when both formats are present.

    A ZIP is never extracted: matching members are read into memory, each capped
    at ``max_file_bytes`` and all together at ``max_total_bytes``, and an archive
    declaring more than ``max_zip_entries`` entries is refused before it is
    opened. In a folder, links and anything outside the folder are skipped.
    """
    path = Path(path)
    files: Dict[str, Tuple[str, bytes]] = {}
    total = 0

    def add(name: str, data: bytes) -> None:
        nonlocal total
        total += len(data)
        if total > max_total_bytes:
            raise ParseError("{}: the follower files add up to more than {} MB".format(
                _display(path), max_total_bytes // (1024 * 1024)))
        files[name] = (name, data)

    if path.is_file() and zipfile.is_zipfile(path):
        directory = _zip_directory_size(path)
        if directory is not None and (
            directory[0] > max_zip_entries or directory[1] > MAX_ZIP_DIRECTORY_BYTES
        ):
            raise ParseError(
                "{}: the ZIP lists {} entries, more than a data download should; "
                "export only 'Followers and following' and try again".format(
                    _display(path), directory[0]))
        try:
            with zipfile.ZipFile(path) as archive:
                for info in archive.infolist():
                    name = info.filename.replace("\\", "/")
                    if info.is_dir() or not (
                        _FOLLOWERS_FILE.search(name) or _FOLLOWING_FILE.search(name)
                    ):
                        continue
                    if info.file_size > max_file_bytes:
                        raise ParseError("{}: larger than {} MB, which is not a follower file".format(
                            _display(name), max_file_bytes // (1024 * 1024)))
                    with archive.open(info) as member:
                        add(name, _read_capped(member, name, max_file_bytes))
        except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError) as error:
            # Damaged, encrypted or unsupported archives.
            raise ParseError("{}: could not read the ZIP file ({})".format(
                _display(path), _display(error))) from None
    elif path.is_dir():
        for item in _walk_files(path):
            name = item.relative_to(path).as_posix()
            if not (_FOLLOWERS_FILE.search(name) or _FOLLOWING_FILE.search(name)):
                continue
            with item.open("rb") as handle:
                add(name, _read_capped(handle, name, max_file_bytes))
    else:
        raise ParseError("{}: not a folder or ZIP file".format(_display(path)))

    def pick(pattern: "re.Pattern[str]") -> List[str]:
        names = [n for n in files if pattern.search(n)]
        json_names = [n for n in names if n.lower().endswith(".json")]
        return sorted(json_names or names, key=_file_order)

    follower_names, following_names = pick(_FOLLOWERS_FILE), pick(_FOLLOWING_FILE)
    if not follower_names or not following_names:
        raise ParseError(
            "could not find followers_1.json and following.json in {}. Request the "
            "'Followers and following' information from Instagram (Accounts Center > "
            "Your information and permissions > Export your information).".format(path)
        )

    def read(names: List[str]) -> ParsedList:
        return merge([_parse_named(n, _decode(files[n][1], n)) for n in names])

    return Account(read(follower_names), read(following_names), follower_names, following_names)


def iso_utc(timestamp: Optional[int]) -> str:
    """A Unix timestamp as an ISO 8601 UTC string, or "" when unknown."""
    if not timestamp:
        return ""
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
