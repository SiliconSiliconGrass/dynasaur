# py-explosive.model
该模块用于进行3D几何网格构建

需要实现 `Mesh2D` 类和 `Mesh3D`类，重点实现纯六面体网格，并使 `Mesh3D` 能够导出到 k 文件中；

`interpolation`子模块是用于插值法构建二维网格的，先实现最基本的线性coons插值，之后可以考虑增加更多插值类型；插值方法应该实现为类，可以被调用(call)

考虑到实际二维网格生成可能把图形分为多个区域分别插值，在公共边界上需要共用节点而非创建重叠的节点，因此需要实现`Edge`类，来记录该Edge上的关键点坐标（使用numpy的NDArray），interpolation函数的输入一般也应该包含Edge类对象。该库的调用者在使用Mesh2D的时候，应当先建立一个空的Mesh2D对象，然后通过Mesh2D对象的`append`方法，传入插值方法（interpolation类）和对应的Edges，来实现向该Mesh2D中添加一块插值区域。这样Mesh2D将有能力识别到相同的Edge（识别其对象id相同即可，也即`is`），以实现“在公共边界上需要共用节点”的目标。在需要的时候，Mesh2D应该有能力输出它的节点坐标列表和四边形顶点id信息（以numpy NDArray形式），

有了Mesh2D后，还需要有Mesh3D方法，暂时只考虑放样：给定一个list of Mesh2D（或一个 list of NDArray形式的节点坐标数组 再加上一个 NDArray 形式的四边形顶点id信息），并确保其中每个Mesh2D的节点个数相同、四边形个数也相同，那么直接按照顺序对应连接棱边，形成六面体网格
