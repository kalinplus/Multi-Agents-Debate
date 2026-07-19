# code/viz 绘图规范（AAAI 2027）

本目录下所有绘图脚本（输出到 `figures/*.png|pdf`）须遵循以下 AAAI 2027 图片硬性要求。
共享入口 `style.py` 已覆盖字体族 / 配色 / 去边框 / 无框 legend；本规范补齐 AAAI 的字号、
线宽、分辨率、字体嵌入等约束。出图前按末尾 Checklist 逐项核对。

## 字体与字号
- AAAI 硬性下限：图内所有文字（轴标题、刻度、图例、图内标注）**≥ 9 pt**。
- 本目录默认 **11 pt + 加粗**（`style.py` 已统一设 `font.size=11 / font.weight=bold /
  axes.labelweight=bold`），以保证投影与缩放后可读；不要在单个脚本里改小或去掉加粗。
- 字体限 **Helvetica（sans-serif）** 或 **Times Roman（serif）**。`style.py` 走 sans-serif
  家族（`DejaVu Sans / Helvetica / Arial`），符合 sans-serif 要求，不要引入其他字体。
- 禁止 Type 3 字体：`style.py` 已设 `pdf.fonttype=42`（TrueType 嵌入）。

## 图内不放标题
- **不要** `plt.title()` / `ax.set_title()`。描述性文字（如 "Scaling Curve of AHA with …"）
  一律写到 LaTeX figure caption，不放图内。
- 图内只保留：坐标轴标签、刻度标签、图例、必要的图内标注。

## 线宽
- 所有线条 / 边框 stroke **≥ 0.5 pt**，禁止 hairline（0 pt 或默认极细线）。
- `style.py` 的 grid `lw=0.6` 已达标；绘数据线时显式给 `lw >= 0.5`。

## 分辨率与导出格式
- 位图 **≥ 300 dpi**：`savefig(..., dpi=300)`。
- 格式仅限 `.pdf` / `.png` / `.jpg`；禁止 `.gif` / `.ps` / `.eps`。优先矢量 PDF。
- 在 matplotlib 内裁剪好：`savefig(..., bbox_inches="tight")`，**不要** 在 LaTeX 里用
  `trim` / `clip` / `viewport` 二次裁剪。

## 颜色与可辨识性
- **背景统一纯白**（`#ffffff`）：图、坐标轴、`savefig.facecolor` 均为纯白，禁止用其它底色或透明。
- 彩色需对比度 ≥ 4.5:1（WCAG 2.0），且**转灰度后仍可区分**。
- `style.py` 的 PALETTE 已按固定 slot 分配；新增系列沿用既有 slot 顺序，不要随意引入新色。
- CMYK：matplotlib 直接产出 RGB，终稿若需 CMYK 在图像工具里转换。

## Checklist（出图前逐项核对）
- [ ] 无 `plt.title()` / `ax.set_title()`
- [ ] 所有文字 ≥ 9 pt（本目录默认 11 pt + 加粗，勿在脚本里改小）
- [ ] 所有线条 / 边框 ≥ 0.5 pt，无 hairline
- [ ] `savefig(dpi=300, bbox_inches="tight")`
- [ ] PDF 字体嵌入、非 Type 3（`pdf.fonttype = 42`）
- [ ] 调用 `style.apply()` + `style.style_axes()` + `style.style_legend()`，配色沿用 PALETTE

## style.py 现状
已覆盖：sans-serif 字体族、**纯白背景**（`SURFACE=#ffffff`）、去 top/right spine、无边框 legend、CVD 验证调色板。
**已统一设置**：`font.size=11`、`font.weight=bold`、`axes.labelweight=bold`、
`savefig.dpi=300`、`pdf.fonttype=42`、`figure/axes/savefig.facecolor=#ffffff`。
