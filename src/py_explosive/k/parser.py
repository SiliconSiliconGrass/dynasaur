"""Numeric parsing shared by keyword-file extractors."""

from __future__ import annotations

import re

NUMBER_RE = re.compile(
    r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eEdD][-+]?\d+)?"
)


def parse_numbers(line: str) -> list[float]:
    """Parse numeric fields, including adjacent fixed-width values.

    LS-DYNA commonly writes values such as ``1.0-2.0`` without a separator.
    A whitespace split is tried first; the regex fallback recovers those
    adjacent values and accepts Fortran-style ``D`` exponents.
    """
    text = line.split("$", 1)[0]
    tokens = text.split()
    try:
        return [
            float(token.replace("d", "e").replace("D", "E"))
            for token in tokens
        ]
    except ValueError:
        return [
            float(token.replace("d", "e").replace("D", "E"))
            for token in NUMBER_RE.findall(text)
        ]
