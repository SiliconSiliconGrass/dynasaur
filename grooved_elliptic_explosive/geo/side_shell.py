import numpy as np
from py_explosive.model import Coons, Mesh2D, Edge
from ._utils import ellipse_curve_lengths, line_interp


def side_shell_mesh2d(A, B, D_outer_ring, num_frag_quarter, groove_width, d):
    mesh = Mesh2D()

    pass