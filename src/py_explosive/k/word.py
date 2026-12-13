"""A complete LS-DYNA keyword block such as ``*NODE``."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Sequence

from .card import KCard


@dataclass
class KWord:
    """A keyword name plus its cards."""

    name: str
    cards: list[KCard] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.name or "\n" in self.name or "\r" in self.name:
            raise ValueError("keyword name must be one non-empty line")

    def render(self) -> str:
        lines = [f"*{self.name}"]
        lines.extend(card.render() for card in self.cards)
        return "\n".join(lines)

    def add(self, *cards: KCard) -> KWord:
        self.cards.extend(cards)
        return self

    def extend(self, cards: Iterable[KCard]) -> KWord:
        self.cards.extend(cards)
        return self

    @property
    def data_cards(self) -> list[KCard]:
        """Return cards excluding ``$`` comment lines."""
        return [card for card in self.cards if not card.is_comment]

    def __repr__(self) -> str:
        return f"KWord({self.name!r}, cards={len(self.cards)})"


def comment_block(lines: Sequence[str]) -> list[KCard]:
    """Turn text lines into comment cards."""
    return [KCard.comment(line) for line in lines]
