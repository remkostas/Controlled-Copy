"""Error codes and document numbers written without their hyphen."""

from __future__ import annotations

import re

# GR299 in any case; "GR 299" only in capitals, so "in 10 minutes" is not read as a code.
_JOINED = r"(?P<joined>[A-Za-z]{2,})(?P<joined_number>\d{2,})"
_SPACED = r"(?P<spaced>[A-Z]{2,}) (?P<spaced_number>\d{2,})"
LOOSE_CODE = re.compile(rf"(?<![\w-])(?:{_JOINED}|{_SPACED})(?![\w-])")


def loose_codes(text: str) -> list[tuple[int, str]]:
    """Position and hyphenated form of everything that could be a code typed without its hyphen
    (GR299 and "GR 299" are GR-299). These are candidates only: "HTTP 404" looks the same, so
    the caller checks each one against the codes the documents really use."""
    return [
        (
            m.start(),
            f"{m['joined'] or m['spaced']}-{m['joined_number'] or m['spaced_number']}".upper(),
        )
        for m in LOOSE_CODE.finditer(text)
    ]
