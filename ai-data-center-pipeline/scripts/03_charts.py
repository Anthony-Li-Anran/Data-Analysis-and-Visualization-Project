"""累计排期、站点构成和观察时长。先运行 02_metrics.py。"""
import numpy as np
import pandas as pd
from matplotlib.ticker import StrMethodFormatter

from _paths import RESULTS
from _pipeline import CUTOFF
from _plots import GRAY, ORANGE, TEAL, bars, grid, heading, plt, save


def cumulative(annual):
    """横轴的整数位置是年末，冻结日单设一个点。"""
    year = CUTOFF.year
    cut = year - 1 + CUTOFF.dayofyear / (366 if CUTOFF.is_leap_year else 365)
    data = annual.set_index("year").loc[2021:] / 1e4
    hist = data.loc[:year - 1, "cum_actual_h100e"]
    actual = data.at[year, "cum_actual_h100e"]
    plan = data.loc[year:, "cum_committed_h100e"]
    added = plan.iloc[-1] - plan.iloc[0]

    fig, ax = plt.subplots(figsize=(11, 5.25))
    heading(fig, f"2027–2030 年排期新增 {added:,.0f} 万 H100e",
            "95 个站点的累计规格算力（万 H100e）    横轴标示各年年末，另列冻结日")
    ax.axvspan(cut, plan.index[-1] + .25, color="#FCF5EF")
    ax.axvline(cut, color=GRAY, ls=":", lw=1.4)
    ax.plot([*hist.index, cut], [*hist, actual], "-o", color=TEAL, lw=2.6, label="历史记录")
    ax.plot([cut, *plan.index], [actual, *plan], "--o", color=ORANGE, lw=2.4,
            markerfacecolor="white", markeredgewidth=1.8, label="后续排期")
    ax.plot(cut, actual, "o", color=TEAL, ms=7)
    ax.annotate(f"冻结日已投运  {actual:,.1f}", (cut, actual), xytext=(-17, 20),
                textcoords="offset points", ha="right", color=TEAL, weight="bold",
                arrowprops=dict(arrowstyle="-", color=TEAL))
    ax.annotate(f"2026 年末  {plan.iloc[0]:,.1f}", (year, plan.iloc[0]), xytext=(28, -20),
                textcoords="offset points", color=ORANGE,
                arrowprops=dict(arrowstyle="-", color=ORANGE))
    ax.text(plan.index[-1], plan.iloc[-1] + 340, f"完整排期  {plan.iloc[-1]:,.1f}",
            ha="right", color=ORANGE, weight="bold")
    ax.set_xticks(data.index)
    ax.set_xlim(data.index[0] - .22, plan.index[-1] + .25)
    ax.set_ylim(0, 7800)
    ax.set_yticks(np.arange(0, 7801, 2000))
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.legend(loc="upper left", frameon=False, ncol=2)
    grid(ax)
    fig.subplots_adjust(left=.10, right=.97, top=.81, bottom=.15)
    save(fig, "01-gap-cumulative", "站内取截至各时点的最高累计值，再跨站求和。连线只连接相邻时点。")


def sites(site):
    top = site.nlargest(18, "planned_h100e")
    n_zero = int((top["actual_h100e"] == 0).sum())
    bars(top["site"], top["actual_h100e"] / 1e4, top["planned_h100e"] / 1e4,
         "02-site-realization", f"规划容量前 {len(top)} 站中，{n_zero} 站尚无投运记录",
         "按规划容量降序（万 H100e）    条形末端为各站已投运容量占规划容量的比例",
         f"从 {len(site)} 站中选取。后续排期计入规划容量。")


def intervals(site):
    lag = site.loc[site["is_operational"], "lag_months"]
    span = site.loc[~site["is_operational"], "span_months"]
    fig, axes = plt.subplots(2, 1, figsize=(11, 5.8), sharex=True, sharey=True)
    heading(fig, "首条记录到首次投运的间隔，与零投运站的观察跨度",
            "按 6 个月分组，纵轴为站点数。两组的观察终点不同。")
    limit = 6 * (int(max(lag.max(), span.max()) / 6) + 1)
    bins = np.arange(0, limit + 1, 6)
    groups = [(lag, TEAL, "已投运", "首条记录至首次正值"),
              (span, ORANGE, "零投运", "首条至末条历史记录")]
    peak = max(np.histogram(values, bins)[0].max() for values in [lag, span])
    for ax, (values, color, label, end) in zip(axes, groups):
        counts, _, _ = ax.hist(values, bins=bins, color=color, rwidth=.90)
        ax.set_ylim(0, peak * 1.25)
        ax.set_xlim(0, limit)
        ax.set_xticks(bins)
        ax.set_yticks([])
        for x, count in zip(bins, counts):
            if count:
                ax.text(x + 3, count + peak * .035, str(int(count)), ha="center", fontsize=11)
        ax.text(1.04, .85, f"{label} {len(values)} 站", transform=ax.transAxes, weight="bold")
        ax.text(1.04, .55, end, transform=ax.transAxes, fontsize=11, color=GRAY)
        ax.text(1.04, .23, f"中位数 {values.median():.1f} 个月", transform=ax.transAxes, color=color)
    axes[-1].set_xlabel("月")
    fig.subplots_adjust(left=.055, right=.735, top=.82, bottom=.20, hspace=.18)
    save(fig, "03-lag-distribution", f"{(lag == 0).sum()} 站首次记录即有正值。零投运站的首次正值日期仍未知。")


if __name__ == "__main__":
    site = pd.read_csv(RESULTS / "site_level.csv")
    cumulative(pd.read_csv(RESULTS / "annual.csv"))
    sites(site)
    intervals(site)
