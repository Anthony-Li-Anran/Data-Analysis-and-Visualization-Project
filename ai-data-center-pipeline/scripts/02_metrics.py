"""生成站点表、年度表和报告摘要。"""
import json

from _paths import RESULTS, write_csv
from _pipeline import CUTOFF, MW, SITE, annual_series, load, site_metrics


def summarize(tl, site, annual):
    op = site[site["is_operational"]]
    pending = site[~site["is_operational"]]
    actual = site["actual_h100e"].sum()
    planned = site["planned_h100e"].sum()
    lag = op["lag_months"]
    year = annual.set_index("year")
    return {
        "cutoff": str(CUTOFF.date()),
        "n_sites": len(site),
        "n_operational": len(op),
        "n_not_operational": len(pending),
        "actual_h100e_total": float(actual),
        "planned_h100e_total": float(planned),
        "pending_h100e_total": float(planned - actual),
        "realization_rate": float(actual / planned),
        "operational_realization_rate": float(actual / op["planned_h100e"].sum()),
        "actual_power_mw_total": float(site["power_mw_actual"].sum()),
        "planned_power_mw_total": float(tl.groupby(SITE)[MW].max().sum()),
        "lag_median_months": float(lag.median()),
        "lag_p10_months": float(lag.quantile(.1)),
        "lag_p90_months": float(lag.quantile(.9)),
        "lag_max_months": float(lag.max()),
        "first_obs_positive": int((lag == 0).sum()),
        "nonoperational_span_median": float(pending["span_months"].median()),
        "nonoperational_span_under_12m": int((pending["span_months"] < 12).sum()),
        "median_realization": float(site["realization"].median()),
        "actual_add_2024_2026": float(year.loc[2024:2026, "add_actual_h100e"].sum()),
        "remaining_2026_h100e": float(year.loc[2026, "gap_h100e"]),
        "committed_add_2027_2030": float(year.loc[2027:2030, "add_committed_h100e"].sum()),
    }


def main():
    tl, dc = load()
    site = site_metrics(tl, dc)
    annual = annual_series(tl)
    summary = summarize(tl, site, annual)
    write_csv(site, "site_level.csv")
    write_csv(annual, "annual.csv")
    (RESULTS / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("全部 {n_sites} 站兑现率 {realization_rate:.2%}，已投运 {n_operational} 站兑现率 "
          "{operational_realization_rate:.2%}，2027–2030 年排期新增 "
          "{committed_add_2027_2030:,.0f} H100e".format(**summary))


if __name__ == "__main__":
    main()
