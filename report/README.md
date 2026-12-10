# 课程报告 LaTeX 协作框架

基于标准 `ctexart` 文档类的极简学术论文协作骨架，不含额外花哨装饰，仅保留三人 Git 并行写作所需的目录结构与基础宏包。

## 目录分工

- `main.tex`：主文件（标题、作者、摘要、目录、章节装配）
- `preamble.tex`：极简导言区（页边距、三线表、插图路径、参考文献）
- `references.bib`：BibTeX 文献库
- `sections/01_data_and_caliber.tex`：研究背景、数据与口径（全组）
- `sections/02_chip_cost.tex`：芯片供给与成本（李安然）
- `sections/03_dc_pipeline.tex`：数据中心产能管线（冯君豪）
- `sections/04_power_efficiency.tex`：电力需求与能效（陈永翾）
- `sections/05_synthesis.tex`：综合讨论与结论（全组）
- `sections/06_appendix.tex`：可复现索引、六维审查与 AI 协作披露（全组）

## 编译命令

在 `report/` 目录下运行：

```powershell
latexmk -xelatex main.tex
```

或在未装 `latexmk` 时运行：

```powershell
xelatex main.tex
bibtex main
xelatex main.tex
xelatex main.tex
```

## 插图说明

`preamble.tex` 已通过 `\graphicspath` 指向三个模块的 `figures/` 目录，正文中直接用标准 `figure` 环境按文件名插图即可，无需复制图片：

```latex
\begin{figure}[htbp]
  \centering
  \includegraphics[width=0.9\textwidth]{01-quarterly-trends.png}
  \caption{图标题}
  \label{fig:example}
\end{figure}
```

## 可选：切换为开源 ElegantPaper 模板

如希望使用成熟开源的工作论文样式，可从 [ElegantLaTeX/ElegantPaper](https://github.com/ElegantLaTeX/ElegantPaper) 下载 `elegantpaper.cls` 放入本目录，再将 `main.tex` 第一行改为 `\documentclass[lang=cn, a4paper, 11pt]{elegantpaper}` 即可。
