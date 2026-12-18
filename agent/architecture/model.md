# `py-explosive.model` 设计文档

## 1. 定位

`model` 负责从边界曲线生成结构化四边形网格，再把拓扑相同的二维网格扫掠成
纯六面体网格，最后交给 `py-explosive.k` 导出 LS-DYNA 文件。

主链路是：

```text
Edge
  -> Interpolation（当前为 Coons）
  -> Mesh2D.append()
  -> Mesh3D.loft()
  -> build_keyword_file()
  -> .k
```

这种分层让几何、拓扑和文件格式互不混杂：Coons 不知道单元编号，
`Mesh2D` 不知道 LS-DYNA，`Mesh3D` 只处理六面体拓扑。

## 2. `Edge`

`Edge.points` 是 `(n >= 2, dimensions)` 的 NumPy 数组，表示按顺序排列的
关键点。点是只读的，避免插值过程中边界被意外修改。

关键点不要求已经等于最终网格节点。`Edge.sample(cells)` 会按累计弦长
等距采样，返回 `cells + 1` 个点。例如一条折线只有三个关键点，也可以插值成
20 个边界节点。

共享边界的规则是“同一个 `Edge` 对象”，而不是“坐标相同”：

```python
shared = Edge(points)
left_region_edges = (bottom_left, shared, top_left, left_outer)
right_region_edges = (bottom_right, right_outer, top_right, shared)
```

两个区域引用同一个 `shared`，`Mesh2D` 就复用它的全部边界节点。
不同 `Edge` 对象即使坐标重合，也不会自动共用内部边界节点；只有端点会按坐标
合并，用于封闭区域角点。

## 3. 线性 Coons 插值

一个区域有四条参数边界，顺序固定为：

```text
                 top
        left +-----------+ right
             |           |
          v  |  interior |  v
             |           |
             +-----------+
                bottom
                    u
```

`Coons(u_cells, v_cells)` 的输出仍按 `bottom, right, top, left` 组织，但调用者
不需要手工排序或调整单条边的存储方向。第一条输入边作为 `bottom`，其余三条边
根据公共端点自动找出 `right`、`top`、`left`。只要四条边在端点处组成闭环，
它们可以按任意顺序传入，每条边也可以正向或反向存储。

输出形状为：

```text
(u_cells + 1, v_cells + 1, dimensions)
```

设底边、右边、顶边、左边分别为 `B(u)`、`R(v)`、`T(u)`、`L(v)`，
四个角点为 `C00, C10, C01, C11`，线性 Coons 曲面为：

```text
S(u, v) =
    (1 - v) B(u) + v T(u)
  + (1 - u) L(v) + u R(v)
  - [(1-u)(1-v) C00 + u(1-v) C10
     + (1-u)v C01 + uv C11]
```

前四项把两条方向相反的边界混合起来，最后一项减掉双线性角点项，避免角点被
重复计入。`u=0/1` 或 `v=0/1` 时，内部修正项自动抵消，因此插值结果严格落在
输入边界上。

第一条边决定 `u` 方向，也决定哪一对对边使用 `u_cells`、哪一对使用 `v_cells`。
内部方向由 `Coons` 根据底边端点自动调整，因此同一个 `Edge` 即使以相反的点
顺序保存，也可以被相邻区域共享。四条边如果无法组成闭合四边形，会直接报错。

如果相邻区域需要沿公共边以相反方向遍历，可传 `reverse_bottom=True`。
这只反转底边的参数方向，不会创建新的 `Edge`，因此边界节点仍然共享。

## 4. `Mesh2D` 装配算法

调用者先创建空网格，再逐块添加区域：

```python
mesh = Mesh2D()
mesh.append(Coons(8, 4), (bottom, right, top, left))
mesh.append(Coons(8, 4), (other_bottom, other_right, other_top, shared))
```

`append()` 的核心过程如下：

1. 如果插值器提供 `order_edges()`，先用它归一化边的拓扑顺序；
2. 调用插值器得到结构化坐标网格；
3. 分别取四条边界；
4. 如果某个 `Edge` 已经出现，按对象 `id` 找到旧节点并复用；
5. 如果是新边界，建立边界节点；
6. 为区域内部节点分配新的全局编号；
7. 按二维网格顺序生成四边形。

节点编号从 1 开始连续增长，便于直接写入 LS-DYNA。四边形顺序为：

```text
(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)
```

区域之间若共享同一条边，则两边必须得到相同数量的采样点。例如左侧区域使用
`Coons(8, 4)`，右侧区域也必须让共享边产生 5 个点。数量不一致时不会生成
T 形连接或重叠节点，而是抛出 `ValueError`。

输出接口为：

```python
mesh.node_coordinates  # (node_count, dimensions)，按 1..N 编号排列
mesh.quad_vertices     # (quad_count, 4)，使用 1-based 节点编号
```

## 5. `Mesh3D` 放样

`Mesh3D.loft(layers)` 接收至少两个 `Mesh2D`。放样前必须满足：

- 每层节点数相同；
- 每层四边形数量和连接拓扑完全相同；
- 所有层坐标维度相同。

满足条件后，第 `k` 层的局部节点 `n` 映射为全局节点
`k * node_count + n`，两层对应四边形直接连接成六面体：

```text
[下层 n1 n2 n3 n4, 上层 n1 n2 n3 n4]
```

这与 LS-DYNA `*ELEMENT_SOLID` 的节点顺序一致。对于二维截面，默认层高为 1，
也可以通过 `layer_offsets` 直接指定每层第三坐标。对于已经包含三维坐标的截面，
第三坐标直接来自输入。

`Mesh3D.from_arrays()` 是不经过 `Mesh2D` 的等价入口：

```python
mesh = Mesh3D.from_arrays(
    [layer_0, layer_1, layer_2],
    quads,
    layer_offsets=[0.0, 2.0, 4.0],
)
```

`hex_signed_volumes()` 把一个六面体拆成六个四面体，用行列式计算带符号体积。
正体积依赖四边形方向和层顺序一致；导出前可检查：

```python
volumes = hex_signed_volumes(mesh.nodes, mesh.hexes)
assert (volumes > 0).all()
```

库不会自动翻转拓扑，因为自动重排会掩盖输入方向错误，使配置更难理解。

## 6. 导出 `.k`

`build_keyword_file()` 生成最基本的可运行实体模型：

```text
*KEYWORD
*TITLE
*NODE
*SECTION_SOLID
*MAT_ELASTIC
*PART
*ELEMENT_SOLID
*CONTROL_TERMINATION
*END
```

也可以直接写文件：

```python
mesh.write_k(
    "outputs/example.k",
    title="example hex mesh",
    material={"ro": 7.85e-9, "e": 210000.0, "pr": 0.3},
    end_time=0.5,
)
```

默认材料参数采用 mm-ton-s 单位制的钢。实际爆炸仿真必须让长度、质量、时间、
应力、密度、EOS 和材料强度参数处于同一单位制；导出器不会替用户做单位换算。

## 7. 完整示例

```python
import numpy as np

from py_explosive.model import Coons, Edge, Mesh2D, Mesh3D


def edge(*points):
    return Edge(np.asarray(points, dtype=float))


layer = Mesh2D()
layer.append(
    Coons(4, 4),
    [
        edge((0.0, 0.0), (10.0, 0.0)),
        edge((10.0, 0.0), (10.0, 10.0)),
        edge((0.0, 10.0), (10.0, 10.0)),
        edge((0.0, 0.0), (0.0, 10.0)),
    ],
)

solid = Mesh3D.loft([layer, layer], layer_offsets=[0.0, 2.0])
solid.write_k("outputs/slab.k", title="two-element-thick slab")
print(solid.summary())
```

## 8. 当前边界与扩展点

- 当前只有线性 Coons；其他插值只要实现
  `__call__(edges) -> (u_nodes, v_nodes, dimensions)` 即可接入；
- 四边形和六面体都必须保持规则拓扑，不支持自动三角化或非结构网格；
- `Mesh2D` 目前不做法向、区域交叉或自接触检查；
- `Mesh3D` 目前只导出一个 part；
- 后续应优先增加网格质量检查、按 part 管理 pid，以及更清晰的边界标签，
  而不是把材料、接触和爆炸参数继续塞进几何类。
