"""Linear Coons patch interpolation."""

from __future__ import annotations

from typing import Sequence

import numpy as np

from ..mesh.edge import Edge

_ENDPOINT_TOLERANCE = 1e-9


def _distance_squared(left: np.ndarray, right: np.ndarray) -> float:
    difference = left - right
    return float(np.dot(difference, difference))


def _same_point(left: np.ndarray, right: np.ndarray) -> bool:
    return bool(
        np.allclose(
            left,
            right,
            rtol=0.0,
            atol=_ENDPOINT_TOLERANCE,
        )
    )


def _touches_point(edge: Edge, point: np.ndarray) -> bool:
    return _same_point(edge.start, point) or _same_point(edge.end, point)


def _orient_sample(
    edge: Edge,
    cells: int,
    desired_start: np.ndarray,
) -> np.ndarray:
    points = edge.sample(cells)
    forward = _distance_squared(points[0], desired_start)
    backward = _distance_squared(points[-1], desired_start)
    return points if forward <= backward else points[::-1]


class Coons:
    """Bilinearly blended Coons patch.

    The first edge is treated as ``bottom``. The remaining three edges may be
    supplied in any order as long as all four edges form a closed loop:
    neighbors are found by shared endpoints, and each edge's stored direction
    is ignored. Bottom and top run left-to-right; right and left run
    bottom-to-top in the resulting parameterization.
    """

    def __init__(
        self,
        u_cells: int,
        v_cells: int,
        *,
        reverse_bottom: bool = False,
    ) -> None:
        if u_cells < 1 or v_cells < 1:
            raise ValueError("Coons divisions must be positive")
        self.u_cells = int(u_cells)
        self.v_cells = int(v_cells)
        self.reverse_bottom = bool(reverse_bottom)

    def order_edges(self, edges: Sequence[Edge]) -> list[Edge]:
        """Return edges in ``bottom, right, top, left`` parameter order."""
        edge_list = list(edges)
        if len(edge_list) != 4:
            raise ValueError("a Coons patch requires four edges")
        if any(not isinstance(edge, Edge) for edge in edge_list):
            raise TypeError("Coons edges must be Edge instances")
        if len({edge.points.shape[1] for edge in edge_list}) != 1:
            raise ValueError("all Coons edges must have the same dimensions")

        bottom = edge_list[0]
        if self.reverse_bottom:
            bottom_start, bottom_end = bottom.end, bottom.start
        else:
            bottom_start, bottom_end = bottom.start, bottom.end
        if _same_point(bottom_start, bottom_end):
            raise ValueError("Coons bottom edge endpoints must be distinct")

        remaining = edge_list[1:]
        right_indices = [
            index
            for index, edge in enumerate(remaining)
            if _touches_point(edge, bottom_end)
        ]
        left_indices = [
            index
            for index, edge in enumerate(remaining)
            if _touches_point(edge, bottom_start)
        ]
        if len(right_indices) != 1 or len(left_indices) != 1:
            raise ValueError(
                "Coons edge endpoints do not form a closed quadrilateral"
            )

        right_index = right_indices[0]
        left_index = left_indices[0]
        if right_index == left_index:
            raise ValueError(
                "Coons edge endpoints do not form a closed quadrilateral"
            )
        top_index = next(
            index
            for index in range(3)
            if index not in {right_index, left_index}
        )
        return [
            bottom,
            remaining[right_index],
            remaining[top_index],
            remaining[left_index],
        ]

    def __call__(self, edges: Sequence[Edge]) -> np.ndarray:
        bottom_edge, right_edge, top_edge, left_edge = self.order_edges(edges)
        bottom = bottom_edge.sample(self.u_cells)
        if self.reverse_bottom:
            bottom = bottom[::-1]
        right = _orient_sample(right_edge, self.v_cells, bottom[-1])
        left = _orient_sample(left_edge, self.v_cells, bottom[0])
        top = _orient_sample(top_edge, self.u_cells, left[-1])

        corners = (bottom[0], bottom[-1], left[-1], right[-1])
        expected = (left[0], right[0], top[0], top[-1])
        if not all(
            _same_point(left_corner, right_corner)
            for left_corner, right_corner in zip(corners, expected)
        ):
            raise ValueError("Coons edge endpoints do not form a closed quadrilateral")

        u = np.linspace(0.0, 1.0, self.u_cells + 1)
        v = np.linspace(0.0, 1.0, self.v_cells + 1)
        bottom_part = (1.0 - v)[None, :, None] * bottom[:, None, :]
        top_part = v[None, :, None] * top[:, None, :]
        left_part = (1.0 - u)[:, None, None] * left[None, :, :]
        right_part = u[:, None, None] * right[None, :, :]
        bilinear = (
            (1.0 - u)[:, None, None] * (1.0 - v)[None, :, None] * bottom[0]
            + u[:, None, None] * (1.0 - v)[None, :, None] * bottom[-1]
            + (1.0 - u)[:, None, None] * v[None, :, None] * left[-1]
            + u[:, None, None] * v[None, :, None] * right[-1]
        )
        return bottom_part + top_part + left_part + right_part - bilinear

    def __repr__(self) -> str:
        return (
            f"Coons(u_cells={self.u_cells}, v_cells={self.v_cells}, "
            f"reverse_bottom={self.reverse_bottom})"
        )
