# Plota 10.3 · Windows 科研绘图

[下载 Windows 版](https://github.com/alyahromagnoli-create/Plota/releases/download/v10.3.0/Plota.exe) · [完整指南](docs/USER_GUIDE.md) · [发布页与示例](https://github.com/alyahromagnoli-create/Plota/releases/tag/v10.3.0) · [反馈问题](https://github.com/alyahromagnoli-create/Plota/issues)

![两组模拟信号的独立样式](docs/images/v103/pair.png)

用同一套排版比较两组实验数据。右键底部标签，选「复制子图」，再对副本选「替换数据…」。改配色时选「否」，就能只改当前子图。

- F1 多图编辑、F2 专注绘图、F3 数据对照，支持从曲线回查原始行。
- 导入前预览前 20 行，可选工作表、指定表头、修改列类型并查看缺失值。
- 27 种图型，支持平滑、峰值、双 Y 轴、断轴、局部放大、非线性拟合和批量模板。
- 底部「＋」新建子图并自动排版，右键可复制、换数据、删除。修复 F3 从多列表切换到少列表时的列索引错误。
- 导出 PNG、PDF、SVG 和独立 Python 绘图脚本。

## 快速开始

Windows 64 位用户请下载 **Plota.exe**，放到可写文件夹后双击运行，无需安装 Python。程序未签名，可对照 SHA256SUMS.txt 核验文件。请保留旧项目及其配套数据目录的备份。

按 F12 阅读内置指南，或下载 PDF / HTML 版。解压 Plota-Examples.zip，按指南第 11 页练习。示例为模拟信号。

1. 点击「导入」，选择 [signal_A.csv](examples/signal_A.csv) 和 [signal_B.csv](examples/signal_B.csv)，确认预览。
2. 选折线图，X 选 Time，Y 选 Signal，点「添加图层」。用底部标签的右键菜单复制并替换数据。
3. 按 Ctrl+S 保存项目。分享可编辑项目时，请同时发送 JSON 和对应的数据目录。程序会在旁边创建 Plota_files 存放副本与缓存。

![多图编辑](docs/images/v103/A.png)

支持 22 种输入扩展名，包括 Excel、CSV、LAMMPS 热力学日志和 HDF5。完整限制见[指南](docs/USER_GUIDE.md)。另见[验证记录](docs/VALIDATION.md)及[更新日志](CHANGELOG.md)。

## 源码运行

建议 Windows x64 + Python 3.12（含 Tcl/Tk）：

```powershell
git clone https://github.com/alyahromagnoli-create/Plota.git
cd Plota
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe desktop.py
```

以下命令用于测试和单文件构建。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest tests -q
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

输出为 `release/Plota.exe`。修改 engine.py 后，构建脚本会同步 engine_source.txt，保证冻结版本可导出同一渲染引擎。仓库不包含虚拟环境、构建缓存、用户数据和 EXE。EXE 位于 Releases。

## 来源与许可

图库来自[SCI Figure Gallery](https://github.com/Chutj/sci-figure-gallery)，分类配色来自[Seaborn](https://seaborn.pydata.org/tutorial/color_palettes.html)，连续色图来自[Scientific Colour Maps / cmcrameri](https://github.com/callumrollo/cmcrameri)。软件内嵌颜色与参考信息，不包含整套论文图片。图像取样色是近似值，不声称复现作者原始色标。

本仓库公开提供源码供查看。未为 Plota 自有代码另行指定开源许可。第三方代码、样式与字体遵循其各自许可，SciencePlots MIT 许可随配置及每个导出包保留。
