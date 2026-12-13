# `py-explosive.k` 设计文档

## 1. 定位

`k` 是项目最底层的 LS-DYNA `.k` 文件输入输出接口。它不包含几何生成算法，
只负责四件事：

1. 把定宽文本解析成可编辑对象；
2. 在不修改内容时保持原文本往返；
3. 生成新的定宽 card；
4. 提供节点、实体单元、壳单元和 part 等常用数据的快速提取。

上层 `py-explosive.model` 只依赖 `KCard`、`KWord` 和 `KeywordFile` 完成导出，
不会直接拼接字符串行。

## 2. 对象模型

| 对象 | 对应内容 | 核心职责 |
| --- | --- | --- |
| `KCard` | 一张 card，也就是一行 | 保存字段、列宽、类型或原始文本 |
| `KWord` | 一个 `*KEYWORD` 块 | 保存关键字名和若干 card |
| `KeywordFile` | 一个完整 `.k` 文件 | 保存文件头、关键字块和文件读写 |

文件按以下顺序组织：

```text
KeywordFile.header
    $ 文件头注释
KeywordFile.keywords
    KWord(name="NODE")
        KCard(...)
        KCard(...)
    KWord(name="ELEMENT_SOLID")
        ...
```

`KCard.line` 和定宽字段是两种互斥表示：

- 从文件解析出的 card 保存 `line`，渲染时原样返回；
- 程序新建的 card 保存 `values + widths + kinds`，按固定列宽生成文本。

这样既不会在“读入再写出”时意外改变 LS-PrePost 文件，也能安全地新建关键字。

## 3. 定宽格式

大部分关键字使用 10 字符字段。`*NODE` 使用 `8/16/16/16/8/8`，
`*ELEMENT_SOLID` 使用 10 个 8 字符字段。显式类型如下：

- `i`：整数，右对齐；
- `f`：浮点数，右对齐；
- `s`：字符串，左对齐。

`format_float()` 优先使用约 10 位有效数字。字段超宽时逐步降低精度；
仍放不下时改用科学计数法。它不会通过静默截断数字来满足列宽。

新建 card 的典型方式：

```python
from py_explosive.k import KCard, typed_card

KCard.header(["nid", "x", "y", "z"], [8, 16, 16, 16])
typed_card(
    [1, 0.0, 0.0, 0.0],
    ["i", "f", "f", "f"],
    [8, 16, 16, 16],
)
```

## 4. 数值与数据提取

`parse_numbers()` 先按空白切分。LS-DYNA 定宽格式经常出现 `1.0-2.0`
这种没有分隔符的相邻数字，此时再用正则表达式恢复；同时兼容
`2.0D-03` 形式的 Fortran 指数。

`KeywordFile` 提供：

- `nodes() -> {nid: (x, y, z)}`
- `solid_elements() -> {eid: (pid, (n1, ..., n8))}`
- `shell_elements() -> {eid: (pid, (n1, ..., n4))}`
- `parts() -> {pid: {"title": ..., "secid": ..., "mid": ...}}`
- `get()` / `get_all()`：按关键字名查找；
- `summary()`：打印主要数据规模。

这些方法面向常见 deck，不做完整的 LS-DYNA 关键字语义校验。需要修改
复杂关键字时，应直接操作对应的 `KWord.cards`，避免把尚未建模的语义硬塞进
通用提取器。

## 5. `*INCLUDE` 处理

有两种用途不同的操作。

### 5.1 递归解析

`KeywordFile.load_resolved()` 从入口文件开始递归替换 `*INCLUDE`：

1. 先相对“当前 include 文件”所在目录查找；
2. 再在调用者给出的 `include_paths` 中查找；
3. 累加当前文件中 `*INCLUDE_PATH` 给出的目录；
4. 用已访问路径集合检测循环引用；
5. 移除被包含文件中的 `*KEYWORD` 和 `*END`，避免嵌套后重复。

该方法适合分析模型，不适合直接回写原文件，因为 include 已经被展开。

### 5.2 流式拆分

`split_geometry_include()` 把一个大型 deck 拆成入口文件和几何 include：

```python
from py_explosive.k import split_geometry_include

split_geometry_include(
    "main.k",
    "geometry.k",
    "main_entry.k",
)
```

它先扫描一次确认确实存在几何关键字，再逐行写两个文件，不构造完整对象树。
默认把 `*NODE`、`*ELEMENT_SOLID`、`*ELEMENT_SHELL` 和 `*SET_SEGMENT`
放入几何文件，并在第一次出现几何块的位置插入 `*INCLUDE`。

输入、入口和几何文件路径必须互不相同，避免误截断源文件。

## 6. 最小示例

```python
from py_explosive.k import KCard, KWord, KeywordFile

deck = KeywordFile(header=["$# example"])
deck.add(KWord("KEYWORD"))
deck.add(
    KWord(
        "CONTROL_TERMINATION",
        [KCard(values=[0.5, 0, 0.0, 0.0, 0.0, 0])],
    )
)
deck.add(KWord("END"))
deck.write("example.k")

copy = KeywordFile.load("example.k")
print(copy.dumps())
```

## 7. 边界与后续扩展

- `*INCLUDE_TRANSFORM` 暂不解析，会明确报错；
- `load_resolved()` 只做 include 展开，不检查节点号冲突；
- 流式拆分只按关键字块移动内容，不分析 part/set 之间的引用；
- 后续可在不破坏三个基础对象的前提下增加关键字专用视图，例如 section、
  material 或 contact 的结构化封装。
