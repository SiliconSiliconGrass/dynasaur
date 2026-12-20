import sys
from pathlib import Path
sys.path.append(Path(__file__).parent.parent)

from geo.cap import cap_mesh2d

import matplotlib.pyplot as plt
import numpy as np

mesh = cap_mesh2d(
    A=50,
    B=40,
    D_outer_ring=8,
    center_plate_x=15,
    center_plate_y=10,
    d=2
)

nodes = np.asarray(mesh._nodes).T
plt.scatter(nodes[0], nodes[1])
plt.axis('equal')
plt.show()