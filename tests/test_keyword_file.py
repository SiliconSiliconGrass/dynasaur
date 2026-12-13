"""Tests for fixed-width keyword cards, extraction, and includes."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from py_explosive.k import (
    KWord,
    KeywordFile,
    parse_numbers,
    split_geometry_include,
)

SAMPLE = """$# sample
*KEYWORD
*TITLE
$# title
Example model
*NODE
       1             0.0             0.0             0.0
       2             1.0             0.0             0.0
       3             1.0             1.0             0.0
       4             0.0             1.0             0.0
       5             0.0             0.0             1.0
       6             1.0             0.0             1.0
       7             1.0             1.0             1.0
       8             0.0             1.0             1.0
*PART
Example part
       1       1       1
*ELEMENT_SOLID
       1       1       1       2       3       4       5       6       7       8
*END
"""


class KeywordFileTest(unittest.TestCase):
    def test_round_trip_and_extraction(self) -> None:
        deck = KeywordFile.loads(SAMPLE)
        self.assertEqual(deck.dumps(), SAMPLE)
        self.assertEqual(len(deck.nodes()), 8)
        self.assertEqual(
            deck.solid_elements()[1],
            (1, (1, 2, 3, 4, 5, 6, 7, 8)),
        )
        self.assertEqual(deck.parts()[1]["title"], "Example part")

    def test_parse_fixed_width_numbers(self) -> None:
        self.assertEqual(parse_numbers("  1.0-2.0   3.5"), [1.0, -2.0, 3.5])
        self.assertEqual(parse_numbers("2.0D-03 4.0"), [2e-3, 4.0])

    def test_write_creates_parent_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "nested" / "copy.k"
            KeywordFile.loads(SAMPLE).write(destination)
            self.assertTrue(destination.is_file())

    def test_split_and_resolve_include(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            entry, geometry = KeywordFile.loads(SAMPLE).split_geometry("mesh.k")
            entry.write(root / "entry.k")
            geometry.write(root / "mesh.k")

            self.assertIn("INCLUDE", list(entry.iter_keyword_names()))
            self.assertNotIn("NODE", list(entry.iter_keyword_names()))
            resolved = KeywordFile.load_resolved(root / "entry.k")
            self.assertEqual(len(resolved.nodes()), 8)
            self.assertEqual(len(resolved.solid_elements()), 1)

    def test_streaming_geometry_split(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.k"
            source.write_text(SAMPLE, encoding="utf-8")
            entry_path, geometry_path = split_geometry_include(
                source,
                root / "geometry.k",
                root / "entry.k",
            )
            resolved = KeywordFile.load_resolved(entry_path)
            geometry = KeywordFile.load(geometry_path)
            self.assertEqual(len(resolved.nodes()), 8)
            self.assertIn("NODE", list(geometry.iter_keyword_names()))

    def test_include_cycle_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = KeywordFile()
            first.add_include("second.k")
            first.add(KWord("END"))
            first.write(root / "first.k")
            second = KeywordFile()
            second.add_include("first.k")
            second.add(KWord("END"))
            second.write(root / "second.k")
            with self.assertRaises(ValueError):
                KeywordFile.load_resolved(root / "first.k")


if __name__ == "__main__":
    unittest.main()
