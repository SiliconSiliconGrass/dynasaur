"""Read, edit, and write an entire LS-DYNA ``.k`` file."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator, Sequence

from .card import KCard
from .parser import parse_numbers
from .word import KWord

Vec3 = tuple[float, float, float]
Element = tuple[int, tuple[int, ...]]

GEOMETRY_KEYWORDS = frozenset(
    {"NODE", "ELEMENT_SOLID", "ELEMENT_SHELL", "SET_SEGMENT"}
)


@dataclass
class KeywordFile:
    """A keyword file containing optional header lines and keyword blocks."""

    keywords: list[KWord] = field(default_factory=list)
    header: list[str] = field(default_factory=list)

    def get(self, name: str) -> KWord | None:
        wanted = name.upper()
        return next(
            (
                keyword
                for keyword in self.keywords
                if keyword.name.upper() == wanted
            ),
            None,
        )

    def get_all(self, name: str) -> list[KWord]:
        wanted = name.upper()
        return [
            keyword
            for keyword in self.keywords
            if keyword.name.upper() == wanted
        ]

    def add(self, keyword: KWord) -> KWord:
        self.keywords.append(keyword)
        return keyword

    def add_include(self, filename: str) -> KWord:
        normalized = filename.strip().replace("\\", "/")
        if not normalized or "\n" in normalized or "\r" in normalized:
            raise ValueError("include filename must be one non-empty line")
        card = KCard(values=[normalized], widths=[80], kinds=["s"])
        return self.add(KWord("INCLUDE", [card]))

    def split_geometry(
        self,
        include_name: str,
        *,
        geometry_keywords: Sequence[str] = tuple(GEOMETRY_KEYWORDS),
    ) -> tuple[KeywordFile, KeywordFile]:
        """Split this deck into an entry deck and geometry include."""
        from .include import split_deck_geometry

        return split_deck_geometry(
            self,
            include_name,
            geometry_keywords=geometry_keywords,
        )

    def dumps(self) -> str:
        blocks = [line.rstrip() for line in self.header]
        blocks.extend(keyword.render() for keyword in self.keywords)
        return "\n".join(blocks) + "\n"

    def write(self, path: str | Path, newline: str = "\n") -> Path:
        destination = Path(path)
        text = self.dumps()
        if newline != "\n":
            text = text.replace("\n", newline)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8", newline="")
        return destination

    @classmethod
    def loads(cls, text: str) -> KeywordFile:
        header: list[str] = []
        keywords: list[KWord] = []
        current: KWord | None = None
        for raw_line in text.splitlines():
            line = raw_line.rstrip()
            if line.lstrip().startswith("*"):
                current = KWord(line.lstrip()[1:].strip())
                keywords.append(current)
            elif current is None:
                if line.strip():
                    header.append(line)
            else:
                current.cards.append(KCard.parse(line))
        return cls(keywords=keywords, header=header)

    @classmethod
    def load(cls, path: str | Path) -> KeywordFile:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
        return cls.loads(text)

    @classmethod
    def load_resolved(
        cls,
        path: str | Path,
        *,
        include_paths: Sequence[str | Path] = (),
    ) -> KeywordFile:
        """Load a deck and recursively inline its ``*INCLUDE`` files."""
        from .include import load_resolved

        return load_resolved(path, include_paths=include_paths)

    def nodes(self) -> dict[int, Vec3]:
        """Return ``*NODE`` data as ``{node_id: (x, y, z)}``."""
        keyword = self.get("NODE")
        result: dict[int, Vec3] = {}
        if keyword is None:
            return result
        for card in keyword.data_cards:
            values = parse_numbers(card.render())
            if len(values) >= 4:
                result[int(values[0])] = (
                    values[1],
                    values[2],
                    values[3],
                )
        return result

    def _elements(self, name: str, node_count: int) -> dict[int, Element]:
        keyword = self.get(name)
        result: dict[int, Element] = {}
        if keyword is None:
            return result
        for card in keyword.data_cards:
            values = parse_numbers(card.render())
            if len(values) >= 2 + node_count:
                result[int(values[0])] = (
                    int(values[1]),
                    tuple(int(value) for value in values[2 : 2 + node_count]),
                )
        return result

    def solid_elements(self) -> dict[int, Element]:
        """Return ``*ELEMENT_SOLID`` as ``{eid: (pid, nodes)}``."""
        return self._elements("ELEMENT_SOLID", 8)

    def shell_elements(self) -> dict[int, Element]:
        """Return ``*ELEMENT_SHELL`` as ``{eid: (pid, nodes)}``."""
        return self._elements("ELEMENT_SHELL", 4)

    def parts(self) -> dict[int, dict[str, object]]:
        """Return basic ``*PART`` data keyed by part ID."""
        result: dict[int, dict[str, object]] = {}
        for keyword in self.get_all("PART"):
            cards = keyword.data_cards
            if len(cards) < 2:
                continue
            title = cards[0].render().strip()
            values = parse_numbers(cards[1].render())
            if not values:
                continue
            result[int(values[0])] = {
                "title": title,
                "secid": int(values[1]) if len(values) > 1 else 0,
                "mid": int(values[2]) if len(values) > 2 else 0,
            }
        return result

    def iter_keyword_names(self) -> Iterator[str]:
        return (keyword.name for keyword in self.keywords)

    def summary(self) -> str:
        return (
            f"keywords={len(self.keywords)} nodes={len(self.nodes())} "
            f"solids={len(self.solid_elements())} "
            f"shells={len(self.shell_elements())}"
        )
