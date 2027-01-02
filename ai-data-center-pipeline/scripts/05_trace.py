"""核对单站记录，例如 python scripts/05_trace.py "Colossus 2"。"""
import argparse

from _pipeline import H100, ITMW, MW, SITE, annual_series, load, site_metrics
from _stage import review_stages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", nargs="?")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()
    tl, dc = load()
    site = site_metrics(tl, dc)
    if args.list or not args.name:
        print("\n".join(sorted(site["site"])))
        return
    stages, review = review_stages(tl, site)
    matches = stages[stages["site"].str.contains(args.name, case=False, regex=False)]
    if matches.empty:
        parser.error("未匹配到站点，请用 --list 查看站名")
    for row in matches.itertuples():
        records = tl[tl[SITE] == row.site].sort_values("Date")
        print(f"\n{row.site}  |  {row.owner_clean}  |  {row.country}")
        print(records[["Date", H100, ITMW, MW, "is_projection"]].to_string(index=False))
        print(f"已投运 {row.actual_h100e:,.0f} / 规划 {row.planned_h100e:,.0f} H100e"
              f" = {row.delivery:.2%}，观察跨度 {row.span_months:.1f} 个月")
        print(f"初分 {row.stage}，细分 {row.stage_refined}")
        if row.is_operational:
            print(f"首次正值 {row.first_op.date()}，距首条记录 {row.lag_months:.1f} 个月")
        else:
            print(review.at[row.site, "reason"])
            print(records.loc[~records["is_projection"], "Construction status"].iloc[-1])
        print(annual_series(records).to_string(index=False))


if __name__ == "__main__":
    main()
