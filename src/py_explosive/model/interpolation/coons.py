"""Linear Coons patch interpolation."""

from __future__ import annotations

from typing import Sequence

import numpy as np

from ..mesh.edge import Edge


def _distance_squared(left: np.ndarray, right: np.ndarray) -> float:
    difference = left - right
    return float(np.dot(difference, difference))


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

    Edges are ordered ``bottom, right, top, left``. Bottom and top normally run
    left-to-right; right and left normally run bottom-to-top. Their stored
    point direction may be reversed because this class orients each sampled
    edge from the patch corners. The corner points must still agree.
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

    def __call__(self, edges: Sequence[Edge]) -> np.ndarray:
        if len(edges) != 4:
            raise ValueError("a Coons patch requires four edges")
        if any(not isinstance(edge, Edge) for edge in edges):
            raise TypeError("Coons edges must be Edge instances")

        bottom = edges[0].sample(self.u_cells)
        if self.reverse_bottom:
            bottom = bottom[::-1]
        right = _orient_sample(edges[1], self.v_cells, bottom[-1])
        left = _orient_sample(edges[3], self.v_cells, bottom[0])
        top = _orient_sample(edges[2], self.u_cells, left[-1])
        if len({edge.points.shape[1] for edge in edges}) != 1:
            raise ValueError("all Coons edges must have the same dimensions")

        corners = (bottom[0], bottom[-1], left[-1], right[-1])
        expected = (left[0], right[0], top[0], top[-1])
        if not all(
            np.allclose(left_corner, right_corner, rtol=0.0, atol=1e-9)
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
