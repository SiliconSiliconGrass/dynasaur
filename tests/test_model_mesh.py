"""Tests for Coons interpolation, shared edges, lofting, and K export."""

from __future__ import annotations

import unittest

import numpy as np

from py_explosive.k import KeywordFile
from py_explosive.model import (
    Coons,
    Edge,
    Mesh2D,
    Mesh3D,
    build_keyword_file,
    hex_signed_volumes,
)


def segment(*points: tuple[float, float]) -> Edge:
    return Edge(np.asarray(points, dtype=float))


def square_patch() -> Mesh2D:
    mesh = Mesh2D()
    mesh.append(
        Coons(2, 2),
        [
            segment((0.0, 0.0), (1.0, 0.0)),
            segment((1.0, 0.0), (1.0, 1.0)),
            segment((0.0, 1.0), (1.0, 1.0)),
            segment((0.0, 0.0), (0.0, 1.0)),
        ],
    )
    return mesh


class InterpolationTest(unittest.TestCase):
    def test_coons_reproduces_boundaries(self) -> None:
        edges = [
            segment((0.0, 0.0), (2.0, 0.0)),
            segment((2.0, 0.0), (2.0, 1.0)),
            segment((0.0, 1.0), (2.0, 1.0)),
            segment((0.0, 0.0), (0.0, 1.0)),
        ]
        grid = Coons(4, 3)(edges)
        self.assertEqual(grid.shape, (5, 4, 2))
        np.testing.assert_allclose(grid[:, 0], np.linspace((0, 0), (2, 0), 5))
        np.testing.assert_allclose(grid[-1, :], np.linspace((2, 0), (2, 1), 4))

    def test_edge_sampling_uses_arc_length(self) -> None:
        edge = segment((0.0, 0.0), (1.0, 0.0), (1.0, 3.0))
        sampled = edge.sample(4)
        np.testing.assert_allclose(
            sampled,
            [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [1.0, 2.0], [1.0, 3.0]],
        )

    def test_reverse_bottom_flips_parameter_direction(self) -> None:
        bottom = segment((0.0, 0.0), (1.0, 0.0))
        right = segment((1.0, 0.0), (1.0, 1.0))
        top = segment((0.0, 1.0), (1.0, 1.0))
        left = segment((0.0, 0.0), (0.0, 1.0))
        grid = Coons(2, 2, reverse_bottom=True)([bottom, left, top, right])
        np.testing.assert_allclose(grid[0, 0], [1.0, 0.0])
        np.testing.assert_allclose(grid[-1, 0], [0.0, 0.0])

    def test_shared_edge_identity_reuses_nodes(self) -> None:
        shared = segment((1.0, 1.0), (1.0, 0.0))
        mesh = Mesh2D()
        mesh.append(
            Coons(2, 2),
            [
                segment((0.0, 0.0), (1.0, 0.0)),
                shared,
                segment((0.0, 1.0), (1.0, 1.0)),
                segment((0.0, 0.0), (0.0, 1.0)),
            ],
        )
        mesh.append(
            Coons(2, 2),
            [
                segment((1.0, 0.0), (2.0, 0.0)),
                segment((2.0, 0.0), (2.0, 1.0)),
                segment((1.0, 1.0), (2.0, 1.0)),
                shared,
            ],
        )
        self.assertEqual(mesh.node_count, 15)
        self.assertEqual(mesh.quad_count, 8)
        self.assertEqual(mesh.node_coordinates.shape, (15, 2))
        self.assertEqual(mesh.quad_vertices.shape, (8, 4))

    def test_shared_edge_requires_matching_divisions(self) -> None:
        shared = segment((1.0, 0.0), (1.0, 1.0))
        mesh = Mesh2D()
        mesh.append(
            Coons(1, 2),
            [
                segment((0.0, 0.0), (1.0, 0.0)),
                shared,
                segment((0.0, 1.0), (1.0, 1.0)),
                segment((0.0, 0.0), (0.0, 1.0)),
            ],
        )
        with self.assertRaises(ValueError):
            mesh.append(
                Coons(1, 3),
                [
                    segment((1.0, 0.0), (2.0, 0.0)),
                    segment((2.0, 0.0), (2.0, 1.0)),
                    segment((1.0, 1.0), (2.0, 1.0)),
                    shared,
                ],
            )
        self.assertEqual(mesh.node_count, 6)
        self.assertEqual(mesh.quad_count, 2)


class Mesh3DTest(unittest.TestCase):
    def test_loft_and_export(self) -> None:
        layer = square_patch()
        mesh = Mesh3D.loft([layer, layer], layer_offsets=[0.0, 2.0])
        self.assertEqual(mesh.hex_count, 4)
        self.assertEqual(mesh.nodes.shape, (18, 3))
        self.assertAlmostEqual(mesh.signed_volume, 2.0)
        self.assertTrue((hex_signed_volumes(mesh.nodes, mesh.hexes) > 0).all())

        deck = build_keyword_file(mesh, title="two layers")
        reloaded = KeywordFile.loads(deck.dumps())
        self.assertEqual(len(reloaded.nodes()), 18)
        self.assertEqual(len(reloaded.solid_elements()), 4)
        self.assertEqual(reloaded.parts()[1]["title"], "two layers")

    def test_loft_rejects_different_topology(self) -> None:
        layer = square_patch()
        other = Mesh2D().append(
            Coons(4, 2),
            [
                segment((0.0, 0.0), (1.0, 0.0)),
                segment((1.0, 0.0), (1.0, 1.0)),
                segment((0.0, 1.0), (1.0, 1.0)),
                segment((0.0, 0.0), (0.0, 1.0)),
            ],
        )
        with self.assertRaises(ValueError):
            Mesh3D.loft([layer, other])


if __name__ == "__main__":
    unittest.main()
