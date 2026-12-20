import numpy as np
from scipy.integrate import cumulative_trapezoid


def ellipse_curve_lengths(A, B, *, theta_min=0, theta_max=np.pi/2, n_grid=10000):
    """
    生成密集椭圆累积弧长表，默认 1/4 椭圆弧，0 rad 为长轴，90 rad 为短轴
    """
    # 密集参数网格
    t = np.linspace(theta_min, theta_max, n_grid + 1)

    # ds/dt
    speed = np.sqrt((A*np.sin(t))**2 + (B*np.cos(t))**2)

    # 累计弧长 s(t)，s[0]=0
    s = cumulative_trapezoid(speed, t, initial=0)
    L = s[-1]  # 椭圆周长

    return t, s


def line_interp(p1: np.ndarray, p2: np.ndarray, n_points: int) -> np.ndarray:
    """
    给定线段的两个端点，生成线段插值点（包含两个端点）

    参数 n_points: 插值后的段数（返回值的shape为[n_points+1, 2]）
    """
    p1 = np.asarray(p1)
    p2 = np.asarray(p2)
    assert p1.shape == (2,) and p2.shape == (2,)
    return np.stack((
        np.linspace(p1[0], p2[0], n_points + 1),
        np.linspace(p1[1], p2[1], n_points + 1),
    ), axis=1)