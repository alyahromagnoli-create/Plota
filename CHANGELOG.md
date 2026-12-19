# Changelog

## v10.3.0

用同一套排版比较两组实验数据。右键底部标签，选「复制子图」，再对副本选「替换数据…」。改配色时选「否」，就能只改当前子图。

- F1 多图编辑、F2 专注绘图、F3 数据对照，支持从曲线回查原始行。
- 导入前预览前 20 行，可选工作表、指定表头、修改列类型并查看缺失值。
- 27 种图型，支持平滑、峰值、双 Y 轴、断轴、局部放大、非线性拟合和批量模板。
- 底部「＋」新建子图并自动排版，右键可复制、换数据、删除。修复 F3 从多列表切换到少列表时的列索引错误。
- 导出 PNG、PDF、SVG 和独立 Python 绘图脚本。

## v7.0.0

- Added an offline searchable palette browser: 1,707 SCI Figure Gallery references, six Seaborn palettes and 22 Scientific Colour Maps.
- Added statistical charts, for 19 total plot types: grouped/horizontal bars, error bars/bands, box/violin, histogram/KDE/ECDF, bubble, forest, hexbin, correlation, step and area plots.
- Expanded inputs to 22 extensions, including XLS/ODS, JSON/JSONL/NDJSON, NumPy, Parquet/Feather and HDF5.
- Preserved category text, literal NA labels and leading-zero identifiers in project snapshots and independent Python exports.
- Kept exported scripts limited to NumPy/Matplotlib, with separate discrete/continuous palette provenance and licenses.
- Improved palette window sizing, correlation-label contrast and Y-column selection synchronization.
- Added an import-ready Excel example and updated Chinese online, PDF and Word guides.
- Validated with 85 source tests; all input formats and plot exports exercised in the standalone EXE.

## v6.0.0

First GitHub release of Plota v6, with synthetic public examples and a complete Chinese user guide.

- Minimal Windows desktop interface with native drag-and-drop data import.
- Excel, delimited text and LAMMPS thermo output readers.
- Line/scatter plots, linear/quadratic fits, matrix heatmaps and filled contours.
- Multiple panels, row/column spans, shared/log axes and custom labels.
- Exact 16:9, 1:1, 4:3 or custom figure dimensions.
- Embedded SciencePlots presets with portable no-LaTeX rendering.
- Project snapshots and reproducible NumPy/Matplotlib-only Python exports.
- Tavotto-compatible main entry and static output names.
- Chinese Markdown, Word and PDF manuals, source build instructions and SHA256 release checksums.
