import numpy as np
from py_explosive.model import Coons, Mesh2D, Edge
from ._utils import ellipse_curve_lengths, line_interp


def cap_mesh2d(A, B, D_outer_ring, center_plate_x, center_plate_y, d):
    mesh = Mesh2D()

    T, S = ellipse_curve_lengths(A, B)
    total_length = S[-1]
    N_arc = int(total_length / d)
    N_r_outer_ring = int(D_outer_ring / d)
    N_cp_x = int(N_arc * center_plate_x / (center_plate_x + center_plate_y))
    N_cp_y = N_arc - N_cp_x

    target_s = np.linspace(0, total_length, N_arc + 1)
    list_t = np.interp(target_s, S, T)
    inner_arc = np.stack((np.cos(list_t) * A, np.sin(list_t) * B), axis=1)

    norms_x, norms_y = B * np.cos(list_t), A * np.sin(list_t)
    _n = ((B * np.cos(list_t))**2 + (A * np.sin(list_t))**2)**0.5
    norms_x /= _n; norms_y /= _n

    outer_arc = inner_arc + (D_outer_ring * np.stack((norms_x, norms_y), axis=1))
    
    radial_0 = line_interp([A, 0], [A + D_outer_ring, 0], N_r_outer_ring)
    radial_90 = line_interp([0, B], [0, B + D_outer_ring], N_r_outer_ring)

    _m = N_cp_y
    radial_m = line_interp(inner_arc[_m], outer_arc[_m], N_r_outer_ring)


    edge_outer_arc_1 = Edge(outer_arc[:_m + 1])
    edge_outer_arc_2 = Edge(outer_arc[_m:])
    edge_inner_arc_1 = Edge(inner_arc[:_m + 1])
    edge_inner_arc_2 = Edge(inner_arc[_m:])
    edge_radial_0_outer_ring = Edge(radial_0)
    edge_radial_m_outer_ring = Edge(radial_m)
    edge_radial_90_outer_ring = Edge(radial_90)
    
    zone_outer_ring_1 = (Coons(N_cp_y, N_r_outer_ring), [
        edge_outer_arc_1,
        edge_radial_m_outer_ring,
        edge_inner_arc_1,
        edge_radial_0_outer_ring
    ])
    zone_outer_ring_2 = (Coons(N_cp_x, N_r_outer_ring), [
        edge_outer_arc_2,
        edge_radial_90_outer_ring,
        edge_inner_arc_2,
        edge_radial_m_outer_ring
    ])


    cp_B = line_interp([0, 0], [center_plate_x, 0], N_cp_x)
    cp_L = line_interp([0, 0], [0, center_plate_y], N_cp_y)
    cp_T = line_interp([0, center_plate_y], [center_plate_x, center_plate_y], N_cp_x)
    cp_R = line_interp([center_plate_x, 0], [center_plate_x, center_plate_y], N_cp_y)
    edge_cp_B = Edge(cp_B)
    edge_cp_L = Edge(cp_L)
    edge_cp_U = Edge(cp_T)
    edge_cp_R = Edge(cp_R)
    zone_center_plate = (Coons(N_cp_x, N_cp_y), [
        edge_cp_B,
        edge_cp_R,
        edge_cp_U,
        edge_cp_L
    ])

    N_r_mp = int((A - center_plate_x + B - center_plate_y) / 2 / d)
    mp_radial_m = line_interp(cp_R[-1], inner_arc[_m], N_r_mp)
    mp_radial_0 = line_interp(cp_B[-1], inner_arc[0], N_r_mp)
    mp_radial_90 = line_interp(cp_L[-1], inner_arc[-1], N_r_mp)

    edge_mp_radial_0 = Edge(mp_radial_0)
    edge_mp_radial_m = Edge(mp_radial_m)
    edge_mp_radial_90 = Edge(mp_radial_90)

    zone_middle_plate_1 = (Coons(N_cp_y, N_r_mp),[
        edge_inner_arc_1,
        edge_mp_radial_m,
        edge_cp_R,
        edge_mp_radial_0
    ])
    zone_middle_plate_2 = (Coons(N_cp_x, N_r_mp),[
        edge_inner_arc_2,
        edge_mp_radial_90,
        edge_mp_radial_m,
        edge_cp_U,
    ])

    mesh.append(*zone_outer_ring_1)
    mesh.append(*zone_outer_ring_2)
    mesh.append(*zone_center_plate)
    mesh.append(*zone_middle_plate_1)
    mesh.append(*zone_middle_plate_2)
    print(mesh.summary())
    return mesh


