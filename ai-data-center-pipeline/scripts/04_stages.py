"""输出建设阶段和业主分组表，并绘制补充图。"""
import matplotlib.dates as dates

from _paths import write_csv
from _pipeline import CUTOFF, SITE, annual_by_site, load, site_metrics
from _plots import GRAY, ORANGE, TEAL, bars, grid, heading, plt, save
from _stage import capacities, review_stages


def timeline(tl, site):
    def date_num(timestamp):
        return dates.date2num(timestamp.to_pydatetime())

    top = site.nlargest(22, "planned_h100e")
    fig, ax = plt.subplots(figsize=(11.8, 8.5))
    heading(fig, f"规划容量前 {len(top)} 站的历史记录和排期",
            "横线连接首末历史记录，绿色从首次出现正算力值起画。橙色菱形逐条标记冻结日后的排期。")
    for i, row in enumerate(top.itertuples()):
        end = date_num(row.last_obs)
        ax.plot([date_num(row.first_obs), end], [i, i], lw=5, color="#BAC7C5")
        if row.is_operational:
            start = date_num(row.first_op)
            ax.plot([start, end], [i, i], color=TEAL, lw=5)
            ax.plot(start, i, "o", color=TEAL, ms=6)
        future = tl.loc[(tl[SITE] == row.site) & tl["is_projection"], "Date"]
        ax.plot(future.map(date_num).to_numpy(), [i] * len(future), "D", ms=5, color=ORANGE)
    ax.axvline(date_num(CUTOFF), color=GRAY, ls="--", lw=1.3)
    ax.set_yticks(range(len(top)))
    ax.set_yticklabels(top["site"], fontsize=10.5)
    ax.set_ylim(len(top) - .45, -.65)
    ax.xaxis.set_major_locator(dates.YearLocator())
    ax.xaxis.set_major_formatter(dates.DateFormatter("%Y"))
    grid(ax, "x")
    fig.subplots_adjust(left=.285, right=.97, top=.885, bottom=.10)
    save(fig, "04-site-timeline", "虚线为冻结日。灰色仅表示尚未记录正值的观察区间。")


def schedule(tl, site):
    """固定冻结日分组，按站列出当年剩余排期和随后各年净增量。"""
    levels = annual_by_site(tl).loc[CUTOFF.year:]
    change = levels.diff()
    change.loc[CUTOFF.year] = levels.loc[CUTOFF.year] - site.set_index("site")["actual_h100e"]
    change.index = [f"remaining_{CUTOFF.year}"] + [f"add_{y}" for y in levels.index[1:]]
    return site[["site", "stage", "stage_refined"]].join(change.T, on="site")


def main():
    tl, dc = load()
    site, _ = review_stages(tl, site_metrics(tl, dc))
    columns = ["site", "stage", "stage_refined", "planned_h100e", "actual_h100e", "has_projection",
               "delivery", "lag_months", "span_months", "country", "owner", "owner_clean"]
    write_csv(site[columns].sort_values("site"), "site_stage.csv")
    write_csv(schedule(tl, site), "schedule_by_site.csv")
    write_csv(capacities(site, "stage"), "stage_counts.csv")
    refined = capacities(site, "stage_refined")
    write_csv(refined, "stage_counts_refined.csv")
    print(refined.round(3).to_string(index=False))
    owners = capacities(site, "owner_clean")
    write_csv(owners, "group_compare.csv")
    timeline(tl, site)
    top = owners[owners["owner_clean"] != "未披露"].head(10)
    bars(top["owner_clean"], top["已投运_M"] * 100, top["承诺容量_M"] * 100,
         "05-owner-split", "按业主分组的规划与已投运容量",
         "已披露业主中规划容量最高的 10 组（万 H100e）    条形末端为容量加权兑现率",
         f"按 Owner 字段去除置信度后缀后分组，未披露业主的 {(site['owner_clean'] == '未披露').sum()} 站不参与排序。")


if __name__ == "__main__":
    main()
