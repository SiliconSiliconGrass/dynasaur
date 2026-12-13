"""A polyline used as a shared boundary between interpolation regions."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Edge:
    """Ordered key points on a boundary.

    The points may be sparse. Interpolation methods sample them by cumulative
    chord length, so the same edge object can be passed to adjacent regions.
    """

    points: np.ndarray

    def __post_init__(self) -> None:
        points = np.asarray(self.points, dtype=float)
        if points.ndim != 2 or points.shape[0] < 2 or points.shape[1] < 2:
            raise ValueError("edge points must have shape (n >= 2, dimensions >= 2)")
        if not np.all(np.isfinite(points)):
            raise ValueError("edge points must be finite")
        if np.any(np.linalg.norm(np.diff(points, axis=0), axis=1) <= 1e-15):
            raise ValueError("adjacent edge points must not coincide")
        points = points.copy()
        points.setflags(write=False)
        object.__setattr__(self, "points", points)

    @property
    def start(self) -> np.ndarray:
        return self.points[0]

    @property
    def end(self) -> np.ndarray:
        return self.points[-1]

    @property
    def length(self) -> float:
        return float(
            np.linalg.norm(np.diff(self.points, axis=0), axis=1).sum()
        )

    def sample(self, cells: int) -> np.ndarray:
        """Return ``cells + 1`` points distributed uniformly by arc length."""
        if cells < 1:
            raise ValueError("edge sampling requires at least one cell")
        segments = np.linalg.norm(np.diff(self.points, axis=0), axis=1)
        cumulative = np.concatenate(([0.0], np.cumsum(segments)))
        distance = np.linspace(0.0, cumulative[-1], cells + 1)
        return np.column_stack(
            [
                np.interp(distance, cumulative, self.points[:, axis])
                for axis in range(self.points.shape[1])
            ]
        )

    def reverse(self) -> Edge:
        """Return a new edge with the opposite parameter direction."""
        return Edge(self.points[::-1])

    def __len__(self) -> int:
        return len(self.points)
