"""Interface implemented by two-dimensional interpolation schemes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Sequence

import numpy as np

if TYPE_CHECKING:
    from ..mesh.edge import Edge


class Interpolation(Protocol):
    """Callable that turns four boundary edges into a structured grid."""

    def __call__(self, edges: Sequence[Edge]) -> np.ndarray:
        """Return coordinates with shape ``(u_nodes, v_nodes, dimensions)``."""
        ...
