"""Pure hexahedral mesh assembled by lofting 2D meshes."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np

from .mesh2d import Mesh2D

_TETRAHEDRA = (
    (0, 1, 2, 6),
    (0, 2, 3, 6),
    (0, 3, 7, 6),
    (0, 7, 4, 6),
    (0, 4, 5, 6),
    (0, 5, 1, 6),
)


def hex_signed_volumes(
    nodes: np.ndarray,
    hexes: np.ndarray,
) -> np.ndarray:
    """Calculate signed volumes using a six-tetrahedron decomposition."""
    points = np.asarray(nodes, dtype=float)[np.asarray(hexes, dtype=int) - 1]
    result = np.zeros(len(points), dtype=float)
    for a, b, c, d in _TETRAHEDRA:
        origin = points[:, a]
        left = points[:, b] - origin
        middle = points[:, c] - origin
        right = points[:, d] - origin
        result += (
            np.einsum("ij,ij->i", left, np.cross(middle, right)) / 6.0
        )
    return result


class Mesh3D:
    """A pure hexahedral mesh with one-based connectivity."""

    def __init__(
        self,
        nodes: np.ndarray,
        hexes: np.ndarray,
        *,
        pid: int = 1,
    ) -> None:
        coordinates = np.asarray(nodes, dtype=float)
        connectivity = np.asarray(hexes)
        if coordinates.ndim != 2 or coordinates.shape[1] != 3:
            raise ValueError("Mesh3D nodes must have shape (n, 3)")
        if not np.all(np.isfinite(coordinates)):
            raise ValueError("Mesh3D nodes must be finite")
        if connectivity.ndim != 2 or connectivity.shape[1] != 8:
            raise ValueError("Mesh3D hexes must have shape (m, 8)")
        if connectivity.size and not np.all(
            connectivity == np.rint(connectivity)
        ):
            raise ValueError("hexahedron node IDs must be integers")
        connectivity = connectivity.astype(np.int64, copy=True)
        if connectivity.size and (
            connectivity.min() < 1 or connectivity.max() > len(coordinates)
        ):
            raise ValueError("hexahedron node IDs are outside the node array")
        if pid < 1:
            raise ValueError("part ID must be positive")

        self.nodes = coordinates.copy()
        self.hexes = connectivity
        self.pid = int(pid)

    @property
    def hex_count(self) -> int:
        return len(self.hexes)

    @property
    def signed_volume(self) -> float:
        return float(hex_signed_volumes(self.nodes, self.hexes).sum())

    @classmethod
    def loft(
        cls,
        layers: Sequence[Mesh2D],
        *,
        layer_offsets: Sequence[float] | None = None,
        pid: int = 1,
    ) -> Mesh3D:
        """Loft topologically identical 2D meshes into hexahedra."""
        if len(layers) < 2:
            raise ValueError("at least two layers are required for lofting")
        topology = layers[0].quad_vertices
        for layer in layers[1:]:
            if not np.array_equal(layer.quad_vertices, topology):
                raise ValueError("all loft layers must share the same quad topology")
        coordinates = [layer.node_coordinates for layer in layers]
        return cls._from_layer_arrays(
            coordinates,
            topology,
            layer_offsets=layer_offsets,
            pid=pid,
        )

    @classmethod
    def from_arrays(
        cls,
        coordinates: Sequence[np.ndarray],
        quads: np.ndarray,
        *,
        layer_offsets: Sequence[float] | None = None,
        pid: int = 1,
    ) -> Mesh3D:
        """Loft coordinate arrays that share one quadrilateral topology."""
        return cls._from_layer_arrays(
            coordinates,
            quads,
            layer_offsets=layer_offsets,
            pid=pid,
        )

    @classmethod
    def _from_layer_arrays(
        cls,
        coordinates: Sequence[np.ndarray],
        quads: np.ndarray,
        *,
        layer_offsets: Sequence[float] | None,
        pid: int,
    ) -> Mesh3D:
        if len(coordinates) < 2:
            raise ValueError("at least two layers are required for lofting")
        arrays = [np.asarray(layer, dtype=float) for layer in coordinates]
        topology = np.asarray(quads)
        if topology.ndim != 2 or topology.shape[1] != 4:
            raise ValueError("quad topology must have shape (n, 4)")
        if topology.size and not np.all(topology == np.rint(topology)):
            raise ValueError("quad node IDs must be integers")
        topology = topology.astype(np.int64, copy=True)

        node_count = len(arrays[0])
        dimension = arrays[0].shape[1] if arrays[0].ndim == 2 else 0
        if dimension not in {2, 3}:
            raise ValueError("layer coordinates must have shape (n, 2 or 3)")
        for layer in arrays:
            if layer.shape != (node_count, dimension):
                raise ValueError("all loft layers must have matching node counts")
        if topology.size and (
            topology.min() < 1 or topology.max() > node_count
        ):
            raise ValueError("quad node IDs are outside the layer coordinates")

        if dimension == 2:
            offsets = (
                np.arange(len(arrays), dtype=float)
                if layer_offsets is None
                else np.asarray(layer_offsets, dtype=float)
            )
            if offsets.shape != (len(arrays),):
                raise ValueError("layer_offsets must have one value per layer")
            stacked = [
                np.column_stack((layer, np.full(node_count, z)))
                for layer, z in zip(arrays, offsets)
            ]
        else:
            if layer_offsets is not None:
                raise ValueError("layer_offsets only apply to 2D layers")
            stacked = arrays

        all_nodes = np.vstack(stacked)
        layer_quads = [
            topology + index * node_count for index in range(len(arrays))
        ]
        hexes = np.concatenate(
            [
                np.column_stack((lower, upper))
                for lower, upper in zip(layer_quads, layer_quads[1:])
            ],
            axis=0,
        )
        return cls(all_nodes, hexes, pid=pid)

    def to_keyword_file(self, **options: object):
        """Build an LS-DYNA keyword file for this mesh."""
        from .keyword import build_keyword_file

        return build_keyword_file(self, **options)

    def write_k(
        self,
        path: str | Path,
        **options: object,
    ) -> Path:
        """Export this mesh to an LS-DYNA ``.k`` file."""
        return self.to_keyword_file(**options).write(path)

    def summary(self) -> str:
        negative = int(
            (hex_signed_volumes(self.nodes, self.hexes) <= 0).sum()
        )
        return (
            f"nodes={len(self.nodes)} hexes={self.hex_count} "
            f"signed_volume={self.signed_volume:.6g} "
            f"nonpositive_hexes={negative}"
        )
