"""followerdiff: offline tools for Instagram's own data download."""

__version__ = "0.1.0"

from .core import (  # noqa: E402
    Account,
    Comparison,
    ParseError,
    ParsedList,
    compare,
    load_account,
    merge,
    normalize_username,
    parse_csv,
    parse_file,
    parse_html,
    parse_json,
    parse_text,
)

__all__ = [
    "Account", "Comparison", "ParseError", "ParsedList", "compare", "load_account",
    "merge", "normalize_username", "parse_csv", "parse_file", "parse_html",
    "parse_json", "parse_text", "__version__",
]
