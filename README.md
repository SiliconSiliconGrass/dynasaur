# py-explosive

面向爆炸与冲击仿真的结构化几何、纯六面体网格和 LS-DYNA `.k` 文件工具。

当前重构完成两条主链路：

```text
Edge -> Coons -> Mesh2D -> Mesh3D -> .k
.k -> KCard / KWord / KeywordFile -> 查询、修改、include、再写出
```

## 快速使用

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
```

读取并检查已有 deck：

```python
from py_explosive import KeywordFile

deck = KeywordFile.load_resolved("outputs/main.k")
print(deck.summary())
print(deck.parts())
```

## 设计文档

- [`agent/architecture/k.md`](agent/architecture/k.md)
- [`agent/architecture/model.md`](agent/architecture/model.md)

## 测试

```powershell
uv run python -m unittest discover -s tests -v
```
