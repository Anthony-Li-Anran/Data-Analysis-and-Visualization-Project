"""与芯片章节一致的配色、字体和图注。"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np

from _paths import FIGURES
from _pipeline import CUTOFF

INK, TEAL, ORANGE, GRAY = "#182C2C", "#00736A", "#B85A32", "#536764"
fonts = {font.name for font in font_manager.fontManager.ttflist}
for name in ("Microsoft YaHei", "Noto Sans CJK SC", "PingFang SC", "SimHei", "Source Han Sans SC"):
    if name in fonts:
        plt.rcParams["font.family"] = name
        break

plt.rcParams.update({
    "font.size": 12, "text.color": INK, "axes.labelcolor": GRAY,
    "axes.unicode_minus": False, "axes.edgecolor": "#AEBCB9",
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "xtick.color": GRAY, "ytick.color": GRAY, "xtick.major.size": 0, "ytick.major.size": 0,
    "svg.fonttype": "path", "svg.hashsalt": "dc-pipeline",
})


def heading(fig, title, subtitle):
    height = fig.get_figheight()
    fig.text(.055, 1 - .18 / height, title, va="top", fontsize=19, weight="bold")
    fig.text(.055, 1 - .58 / height, subtitle, va="top", fontsize=11.5, color=GRAY)


def grid(ax, axis="y"):
    ax.set_axisbelow(True)
    ax.grid(axis=axis, color="#DFE7E5", lw=.8)


def save(fig, name, note):
    fig.text(.055, .025, f"来源  Epoch AI，{CUTOFF.date()} 冻结。{note}",
             fontsize=10.5, color=GRAY, va="bottom")
    FIGURES.mkdir(exist_ok=True)
    fig.savefig(str(FIGURES / f"{name}.png"), dpi=180, facecolor="white")
    svg = FIGURES / f"{name}.svg"
    fig.savefig(str(svg), facecolor="white")
    plt.close(fig)
    # 不保留不同版本 Matplotlib 写入的行尾空格和构建时间。
    lines = svg.read_text(encoding="utf-8").splitlines()
    cleaned = [s.rstrip() for s in lines if "<dc:date>" not in s]
    svg.write_bytes(("\n".join(cleaned) + "\n").encode("utf-8"))


def bars(labels, actual, planned, name, title, subtitle, note):
    """传入按规划降序的容量，单位为万 H100e。"""
    n = len(labels)
    fig, ax = plt.subplots(figsize=(11, 2.3 + .30 * n))
    y = np.arange(n)
    ax.barh(y, actual, color=TEAL, height=.66, label="已投运")
    ax.barh(y, planned - actual, left=actual, height=.66, color="#E7B499", label="尚未投运")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=11)
    ax.set_xlim(0, planned.max() * 1.15)
    ax.set_ylim(n - .4, -.6)
    for i, (value, total) in enumerate(zip(actual, planned)):
        ax.text(total + planned.max() * .016, i, f"{value / total:.1%}", va="center",
                fontsize=11, color=ORANGE if value == 0 else INK)
    ax.legend(loc="lower right", frameon=False, fontsize=11)
    grid(ax, "x")
    heading(fig, title, subtitle)
    fig.subplots_adjust(left=.32 if n > 10 else .21, right=.97,
                        top=1 - .96 / fig.get_figheight(), bottom=.70 / fig.get_figheight())
    save(fig, name, note)
