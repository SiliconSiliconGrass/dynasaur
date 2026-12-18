"""Topology-preserving assembly of structured quadrilateral regions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from ..interpolation.base import Interpolation
from .edge import Edge

_COORDINATE_TOLERANCE = 1e-9


@dataclass
class _SharedEdge:
    edge: Edge
    coordinates: np.ndarray
    node_ids: np.ndarray


class Mesh2D:
    """A collection of interpolation regions with shared boundary nodes."""

    def __init__(self) -> None:
        self._nodes: list[np.ndarray] = []
        self._quads: list[tuple[int, int, int, int]] = []
        self._corner_nodes: dict[tuple[int, ...], int] = {}
        self._shared_edges: dict[int, _SharedEdge] = {}
        self._dimension: int | None = None

    def append(
        self,
        interpolation: Interpolation,
        edges: Sequence[Edge],
    ) -> Mesh2D:
        """Interpolate and append one four-sided region.

        Interpolators may expose an ``order_edges`` method to normalize an
        arbitrary closed edge ordering before meshing. Passing the exact same
        ``Edge`` object to another region reuses every sampled boundary node.
        """
        edge_list = list(edges)
        if len(edge_list) != 4:
            raise ValueError("a mesh region requires four edges")
        if any(not isinstance(edge, Edge) for edge in edge_list):
            raise TypeError("mesh region edges must be Edge instances")
        if len({id(edge) for edge in edge_list}) != 4:
            raise ValueError("one Edge object cannot occupy two sides")

        order_edges = getattr(interpolation, "order_edges", None)
        if callable(order_edges):
            ordered_edges = list(order_edges(edge_list))
            if (
                len(ordered_edges) != 4
                or {id(edge) for edge in ordered_edges}
                != {id(edge) for edge in edge_list}
            ):
                raise ValueError(
                    "order_edges must return the same four Edge objects"
                )
            edge_list = ordered_edges

        grid = np.asarray(interpolation(edge_list), dtype=float)
        if grid.ndim != 3 or min(grid.shape[:2]) < 2:
            raise ValueError(
                "interpolation must return (u_nodes, v_nodes, dimensions)"
            )
        if not np.all(np.isfinite(grid)):
            raise ValueError("interpolation returned non-finite coordinates")

        reused_ids: dict[int, np.ndarray] = {}
        for edge, points in (
            (edge_list[1], grid[-1, :, :]),
            (edge_list[2], grid[:, -1, :]),
            (edge_list[3], grid[0, :, :]),
            (edge_list[0], grid[:, 0, :]),
        ):
            record = self._shared_edges.get(id(edge))
            if record is not None:
                reused_ids[id(edge)] = self._reuse_edge_nodes(
                    record,
                    edge,
                    points,
                )

        dimension = grid.shape[2]
        if self._dimension is None:
            self._dimension = dimension
        elif dimension != self._dimension:
            raise ValueError("all Mesh2D regions must use the same dimensions")

        id_grid = np.full(grid.shape[:2], -1, dtype=np.int64)
        boundaries = (
            (edge_list[0], grid[:, 0, :]),
            (edge_list[1], grid[-1, :, :]),
            (edge_list[2], grid[:, -1, :]),
            (edge_list[3], grid[0, :, :]),
        )
        for side, (edge, points) in enumerate(boundaries):
            node_ids = (
                self._create_edge_nodes(edge, points)
                if id(edge) not in reused_ids
                else reused_ids[id(edge)]
            )
            self._write_boundary(id_grid, side, node_ids)

        for u_index in range(1, grid.shape[0] - 1):
            for v_index in range(1, grid.shape[1] - 1):
                id_grid[u_index, v_index] = self._new_node(
                    grid[u_index, v_index]
                )
        if np.any(id_grid < 1):
            raise RuntimeError("internal error: boundary node assignment incomplete")

        for u_index in range(grid.shape[0] - 1):
            for v_index in range(grid.shape[1] - 1):
                self._quads.append(
                    (
                        int(id_grid[u_index, v_index]),
                        int(id_grid[u_index + 1, v_index]),
                        int(id_grid[u_index + 1, v_index + 1]),
                        int(id_grid[u_index, v_index + 1]),
                    )
                )
        return self

    def _new_node(self, point: np.ndarray) -> int:
        self._nodes.append(np.asarray(point, dtype=float).copy())
        return len(self._nodes)

    def _corner_key(self, point: np.ndarray) -> tuple[int, ...]:
        rounded = np.rint(point / _COORDINATE_TOLERANCE).astype(np.int64)
        return tuple(int(value) for value in rounded)

    def _corner_node(self, point: np.ndarray) -> int:
        key = self._corner_key(point)
        node_id = self._corner_nodes.get(key)
        if node_id is None:
            node_id = self._new_node(point)
            self._corner_nodes[key] = node_id
        return node_id

    def _create_edge_nodes(
        self,
        edge: Edge,
        points: np.ndarray,
    ) -> np.ndarray:
        node_ids = np.empty(len(points), dtype=np.int64)
        node_ids[0] = self._corner_node(points[0])
        node_ids[-1] = self._corner_node(points[-1])
        for index in range(1, len(points) - 1):
            node_ids[index] = self._new_node(points[index])
        self._shared_edges[id(edge)] = _SharedEdge(
            edge=edge,
            coordinates=points.copy(),
            node_ids=node_ids.copy(),
        )
        return node_ids

    def _reuse_edge_nodes(
        self,
        record: _SharedEdge,
        edge: Edge,
        points: np.ndarray,
    ) -> np.ndarray:
        if record.edge is not edge:
            raise RuntimeError("Edge identity collision while appending a region")
        if points.shape != record.coordinates.shape:
            raise ValueError(
                "shared edges must use the same boundary division count"
            )
        if np.allclose(points, record.coordinates, rtol=0.0, atol=1e-9):
            return record.node_ids
        if np.allclose(points, record.coordinates[::-1], rtol=0.0, atol=1e-9):
            return record.node_ids[::-1]
        raise ValueError("shared edge coordinates changed between regions")

    @staticmethod
    def _write_boundary(
        id_grid: np.ndarray,
        side: int,
        node_ids: np.ndarray,
    ) -> None:
        if side == 0:
            target = id_grid[:, 0]
        elif side == 1:
            target = id_grid[-1, :]
        elif side == 2:
            target = id_grid[:, -1]
        else:
            target = id_grid[0, :]
        conflict = (target >= 1) & (target != node_ids)
        if np.any(conflict):
            raise ValueError("adjacent region corners produced inconsistent nodes")
        target[:] = node_ids

    @property
    def node_coordinates(self) -> np.ndarray:
        """Global coordinates in node-ID order; IDs are one-based."""
        if not self._nodes:
            return np.empty((0, self._dimension or 0), dtype=float)
        return np.vstack(self._nodes)

    @property
    def quad_vertices(self) -> np.ndarray:
        """Quad connectivity with shape ``(quad_count, 4)`` and one-based IDs."""
        return np.asarray(self._quads, dtype=np.int64).reshape(-1, 4)

    @property
    def node_count(self) -> int:
        return len(self._nodes)

    @property
    def quad_count(self) -> int:
        return len(self._quads)

    def summary(self) -> str:
        return f"nodes={self.node_count} quads={self.quad_count}"
