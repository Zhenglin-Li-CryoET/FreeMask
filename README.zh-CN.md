# FreeMask 中文教程

[English](README.md) · [下载 v0.3.0 安装包](wheels/chimerax_freemask-0.3.0-py3-none-any.whl)

FreeMask 在 ChimeraX 中用球形笔刷圈选三维范围，按密度筛选、雕刻表面并导出浮点 MRC 掩膜。处理使用参考图的完整正交网格，支持各轴采样间距不同，原图保持不变。

## 安装与升级

所有命令均在 **ChimeraX 窗口底部的命令行**执行。若已安装旧版，请先保存结果，按[卸载步骤](#卸载)移除旧版并重启，再安装新版。

**安装包方式**　点击上方链接下载 wheel，无需解压。把示例路径替换为本机实际路径，保留双引号。

```text
toolshed install "/path/to/chimerax_freemask-0.3.0-py3-none-any.whl"
```

**源码方式**　也可以从 GitHub 选择 **Code → Download ZIP**，解压后找到同时包含 `bundle_info.xml` 和 `src/` 的目录。任选下面一条命令，换成实际目录。

| 系统 | ChimeraX 命令示例 |
| --- | --- |
| Windows | `devel install "C:/Users/YourName/Downloads/FreeMask-main"` |
| macOS | `devel install "/Users/YourName/Downloads/FreeMask-main"` |
| Linux | `devel install "/home/yourname/Downloads/FreeMask-main"` |

插件需要 ChimeraX 桌面版的工具栏、Map、Surface、UI 等组件，以及 NumPy 和 SciPy ≥ 1.6。安装完成后重启 ChimeraX，点击顶部 **FreeMask → Panel** 打开面板。也可以选择 **Tools → Volume Data → FreeMask** 或执行 `ui tool show FreeMask`。

## 第一次绘制

1. 在 ChimeraX 打开 MRC，用 Volume Viewer 调整等值面。点击 **Refresh**，在 **Map** 中选图并点 **Load**。阈值初始值取最低表面等级，无等值面时取 0。
2. 选 **Move**，在三维视图中按住右键拖动橙色球。球从当前位置相对移动，面板中的 **Center (Å)** 会显示球心坐标。**先按住 Shift 再按右键**，上下拖动调整深度。切换方向前先松开右键。
3. 设置 **Radius (Å)**，点 **Stamp** 盖一个球。选 **Entire region**，调节 **Live preview and export** 下的参数。
4. 在参考图上直接观察叠加预览。青绿色表示 0.5 等值面，开启软边或低通后，半透明蓝色表示 0.1 外缘。点 **Save MRC…** 选择文件夹和文件名，默认扩展名为 `.mrc`。

## 顶部 FreeMask 选项卡

| 分组 | 按钮与操作 |
| --- | --- |
| Map | **Panel** 打开参数面板。**Load** 载入所选图，重新载入并确认后会清空当前编辑。 |
| Brush | **Move** 只移动球。**Paint** 右键拖动连续绘制。**Erase** 擦除。画多个分离区域时用 Move 跨过空隙。 |
| Brush | **Center** 将球移回图中心。**Stamp** 在当前位置加一个球，擦除模式下减一个球。**Undo** 撤销当前阶段的操作，视内存用量最多保留 10 步。 |
| Surface | **Build** 按条件生成表面。**Mesh** 切换三角网格。将球心移到边界，选 **Pull** 短距离拖动，可向外拉或向内推。插件对体素做局部形变并更新 0.5 等值面，不支持逐顶点选择。 |
| Output | **Save** 直接打开保存窗口，保存当前预览的完整网格。取消不会清空编辑。 |

取消勾选 **Right drag · Shift for depth** 可恢复原有右键操作。选择工具栏中的 Move、Paint、Erase 或 Pull 会重新启用笔刷。

### 如何选择生成方式

| Selection | 适用场景 |
| --- | --- |
| Entire region | 完全按手绘范围生成，忽略参考密度。 |
| Keep density ≥ threshold | 用大球包住目标，保留范围内大于等于阈值的密度。 |
| Exclude density ≥ threshold | 保留范围内低于阈值的部分。低于阈值的噪声也会被选中。若要在扩张和软边处理后仍排除高密度区域，勾选 **Clip to original selection**。 |

**重新点击 Build surface 会从最初绘制区重新筛选，丢弃雕刻和撤销历史。** 首次 Build 前，调整密度条件会自动预览，可以直接保存。Build 后若更改筛选条件，需重新 Build 或返回绘制区。**Back to region** 返回原绘制区，也会丢弃表面编辑。请先生成并保存需要保留的结果。

例如要分别导出同一区域中的密度和空白部分，先用 Keep 生成并保存，再保持阈值不变，切换 Exclude，另存为新文件。若希望两者在绘制区内有限密度体素上完全互补，请勿雕刻并把四个后处理参数设为 0。

### 后处理顺序

1. **Smooth σ** 默认 1 px。高斯平滑后以 0.5 二值化。过大会抹掉细小结构。
2. **Extend** 默认 0 px。正值扩张，负值收缩。
3. **Soft edge** 默认 3 px。边缘外按半余弦从 1 降到 0。设为 0 输出硬边。
4. **Low pass (Å)** 默认关闭。对软边处理后的浮点掩膜做高斯低通。输入半幅分辨率 R，滤波器在空间频率 1/R 处的理论振幅为一半，σ 约为 0.1874 × R Å。数值越大越模糊，设为 0 关闭。滤波分别考虑每个轴的采样间距。
5. **Clip to original selection** 默认关闭。勾选后在最后一步把原绘制范围和密度条件以外的值清零，可能截断软边和拉伸区域。

前三项按体素计算。若每个体素为 2 Å，3 px 的软边宽度为 6 Å。各轴采样不同时，同样的 px 对应的物理长度也不同。算法借鉴 RELION，未验证数值完全一致。

## 常见问题

- **右键无反应**　确认已 Load，点 Move，检查右键复选框，在三维视图内拖动。若坐标变化但球不可见，点 Center。仍无反应时查看 **Tools → General → Log**。
- **选区为空**　先用 Entire region 检查笔迹是否落在图内。Keep 模式可降低阈值，Exclude 模式可提高阈值。还可尝试减小平滑或收缩量。
- **输出看不出变化**　请确认 FreeMask preview 可见。拖动时会短暂显示原始笔迹，停止调整后会自动更新。每次从编辑数据重新计算，反复调整不会叠加滤波。
- **导出范围**　保存会等待最新参数生效，写出完整的 float32 网格，即使视图已裁剪。MRC 保存网格数据，不记录临时场景变换。
- **大图计算慢**　全分辨率预览、撤销副本和距离变换可能占用数 GB 内存，建议先用小图试画。

## 卸载

保存结果并关闭 FreeMask。在 ChimeraX 命令行执行以下命令，随后重启 ChimeraX。源码和 wheel 安装均可使用此方法。已保存的 MRC 文件会保留。

```text
toolshed uninstall ChimeraX-FreeMask
```

## 验证

安装 NumPy 和 SciPy 后在仓库根目录运行 `python -m unittest discover -s tests -v`。安装 PyQt6 后还会执行离屏鼠标测试。测试使用模拟相机，完整 ChimeraX 桌面交互和 MRC 导出后重新读取仍待实机验证。
