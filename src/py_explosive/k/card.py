"""One fixed-width card in an LS-DYNA keyword file."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

DEFAULT_FIELD_WIDTH = 10
FLOAT_PRECISION = 10
_NUMBER_CHARS = frozenset("0123456789.+-eEdD")


def format_int(value: object, width: int = DEFAULT_FIELD_WIDTH) -> str:
    """Return a right-aligned integer field."""
    return f"{int(value):>{width}d}"


def format_float(
    value: object,
    width: int = DEFAULT_FIELD_WIDTH,
    precision: int = FLOAT_PRECISION,
) -> str:
    """Return a fixed-width float, reducing precision only when necessary."""
    number = float(value)
    text = f"{number:.{precision}g}"
    if len(text) > width:
        for digits in range(precision - 1, 0, -1):
            candidate = f"{number:.{digits}g}"
            if len(candidate) <= width:
                text = candidate
                break
        else:
            text = f"{number:.1e}"
    if "." not in text and "e" not in text.lower() and len(text) + 2 <= width:
        text += ".0"
    return f"{text:>{width}}"


def format_str(value: object, width: int = DEFAULT_FIELD_WIDTH) -> str:
    """Return a left-aligned string field."""
    return f"{str(value):<{width}}"


def _guess_kind(value: object) -> str:
    if isinstance(value, bool):
        return "i"
    if isinstance(value, int):
        return "i"
    if isinstance(value, float):
        return "f"
    text = str(value)
    return "f" if text and all(character in _NUMBER_CHARS for character in text) else "s"


@dataclass
class KCard:
    """One line in a keyword block.

    Parsed cards keep ``line`` so an unmodified deck round-trips byte-for-byte
    apart from line-ending normalization. Generated cards use ``values``,
    ``widths``, and ``kinds`` to render fixed-width fields.
    """

    values: Sequence[object] = field(default_factory=list)
    widths: Sequence[int] = field(default_factory=list)
    kinds: Sequence[str] = field(default_factory=list)
    line: str | None = None

    def render(self) -> str:
        if self.line is not None:
            return self.line.rstrip()
        chunks: list[str] = []
        for index, value in enumerate(self.values):
            width = (
                self.widths[index]
                if index < len(self.widths)
                else DEFAULT_FIELD_WIDTH
            )
            kind = (
                self.kinds[index]
                if index < len(self.kinds)
                else _guess_kind(value)
            )
            if kind == "i":
                chunks.append(format_int(value, width))
            elif kind == "f":
                chunks.append(format_float(value, width))
            else:
                chunks.append(format_str(value, width))
        return "".join(chunks).rstrip()

    @property
    def is_comment(self) -> bool:
        """Whether this card is an LS-DYNA ``$`` comment."""
        return self.render().lstrip().startswith("$")

    @classmethod
    def parse(cls, line: str) -> KCard:
        """Keep a source line verbatim for lossless round trips."""
        return cls(line=line)

    @classmethod
    def comment(cls, text: str) -> KCard:
        """Create a comment card."""
        line = text if text.lstrip().startswith("$") else f"$# {text}"
        return cls(line=line)

    @classmethod
    def header(cls, names: Sequence[str], widths: Sequence[int]) -> KCard:
        """Create an LS-PrePost-style ``$#`` field heading."""
        chunks = ["$#"]
        for index, name in enumerate(names):
            width = widths[index] if index < len(widths) else DEFAULT_FIELD_WIDTH
            effective = width - 2 if index == 0 else width
            chunks.append(f"{name:>{effective}}")
        return cls(line="".join(chunks))


def typed_card(
    values: Sequence[object],
    kinds: Sequence[str],
    widths: Sequence[int] | None = None,
) -> KCard:
    """Create a card with explicit field kinds."""
    generated_widths = (
        list(widths)
        if widths is not None
        else [DEFAULT_FIELD_WIDTH] * len(values)
    )
    return KCard(values=list(values), widths=generated_widths, kinds=list(kinds))
