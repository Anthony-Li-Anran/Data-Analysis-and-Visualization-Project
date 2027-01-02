"""按原行序导出台账，核对报告口径和跨表恒等式。审计失败返回非零退出码。"""
import hashlib
import json

import numpy as np
import pandas as pd

from _paths import BASE, RESULTS, REVIEW, write_csv
from _pipeline import CUTOFF, H100, ITMW, MW, OPS, SITE, load, site_metrics
from _stage import BUILD, CIVIL, MEP, capacities, keywords, review_stages


def row_audit(tl, stages):
    """仅按站名映射汇总列，保留原始时间线的顺序和键。"""
    site = stages.set_index("site")
    names = tl[SITE]
    text = tl["Construction status"].fillna("")
    return pd.DataFrame({
        "site": names, "date": tl["Date"].dt.strftime("%Y-%m-%d"),
        "is_projection": tl["is_projection"], "h100e": tl[H100],
        "it_power_mw": tl[ITMW], "power_mw": tl[MW], "buildings_operational": tl[OPS],
        "is_first_actual_obs": tl["Date"].eq(names.map(site["first_obs"])),
        "is_first_operational": tl["Date"].eq(names.map(site["first_op"])),
        "defines_planned_max": tl[H100].eq(names.map(site["planned_h100e"])),
        "excluded": False, "exclude_reason": "",
        "site_stage": names.map(site["stage_refined"]),
        "status_keywords_hit": text.map(keywords), "status_len": text.str.len(),
    })


def state_audit(tl, stages, review):
    last = (tl[~tl["is_projection"]].sort_values("Date")
            .drop_duplicates(SITE, keep="last").set_index(SITE))
    zero = stages[~stages["is_operational"]].set_index("site")
    result = pd.DataFrame({
        "assigned_stage": zero["stage"], "plan_h100e": zero["planned_h100e"],
        "obs_span_months": zero["span_months"].round(1), "last_obs": zero["last_obs"],
        "it_power_mw": last.loc[zero.index, ITMW], "buildings_operational": last.loc[zero.index, OPS],
        "status_text": last.loc[zero.index, "Construction status"],
    }).join(review[["manual_stage", "reason"]])
    result["keywords_hit"] = result["status_text"].map(keywords)
    result["coarse_agree"] = result["assigned_stage"].eq(
        result["manual_stage"].replace({MEP: BUILD, CIVIL: BUILD}))
    return result.rename_axis("site").reset_index()


def caliber(tl):
    fields = [H100, ITMW, MW]
    actual = tl[~tl["is_projection"]].groupby(SITE)[fields].max().sum()
    planned = tl.groupby(SITE)[fields].max().sum()
    scale = [1e6, 1e3, 1e3]
    out = pd.DataFrame({
        "caliber": ["H100e", "IT 功率", "总功率"],
        "actual": (actual / scale).round(3), "planned": (planned / scale).round(3),
        "unit": ["M H100e", "GW", "GW"], "rate_pct": (100 * actual / planned).round(2),
        "multiplier": (planned / actual).round(3),
    })
    for scope, col in [("it", ITMW), ("total", MW)]:
        for window, values in [("actual", actual), ("planned", planned)]:
            out.loc[H100, f"density_per_{scope}_mw_{window}"] = round(values[H100] / values[col], 1)
    return out.reset_index(drop=True)


def definitions(tl, site, units):
    a = site.set_index("site")["actual_h100e"]
    p = site.set_index("site")["planned_h100e"]
    future = tl[tl["is_projection"]].groupby(SITE)[H100].max()
    rows = []

    def add(label, plan, note):
        actual = a.loc[plan.index].sum()
        rows.append([label, len(plan), actual / 1e6, plan.sum() / 1e6,
                     "M H100e", 100 * actual / plan.sum(), note])

    add("A 全部站点", p, "按规划容量加权")
    add("B 有后续排期", p.loc[future.index], "历史和排期合取最高值")
    add("C 只用排期定义规划", future, "同 B 的站点，分母只取排期最高值")
    add("G 已投运", p[a > 0], "剔除历史容量为零的站点")
    rates = (a / p).loc[future.index]
    rows.append(["D 有排期站点的兑现率中位数", len(rates), None, None, "%",
                 100 * rates.median(), "站点等权"])
    for label, row in zip(["E IT 功率", "F 设施总功率"], units.iloc[1:].itertuples()):
        rows.append([label, len(site), row.actual, row.planned, "GW", row.rate_pct, "按功率加权"])
    return pd.DataFrame(rows, columns=["definition", "n_sites", "actual", "planned", "unit",
                                       "rate_pct", "note"]).round({"actual": 3, "planned": 3, "rate_pct": 2})


def cutoff_sensitivity(tl):
    """固定全排期分母。正向平移会引入排期，仅作假设情景。"""
    planned = tl.groupby(SITE)[H100].max().sum()
    rows = []
    for shift in [-60, -30, 0, 30, 60]:
        cutoff = CUTOFF + pd.Timedelta(days=shift)
        included = tl[tl["Date"] <= cutoff]
        value = included.groupby(SITE)[H100].max().sum()
        rows.append([shift, cutoff.date(), len(included), int(included["is_projection"].sum()),
                     round(value / 1e6, 3), round(planned / 1e6, 3), round(100 * value / planned, 2)])
    return pd.DataFrame(rows, columns=["cutoff_shift_days", "cutoff", "included_rows",
                                       "included_projection_rows", "included_M", "planned_M", "rate_pct"])


def audit(tl, dc, stages, rows, states):
    hist = tl[~tl["is_projection"]]
    snap = dc.set_index("Name")["Current H100 equivalents"]
    actual = hist.groupby(SITE)[H100].max()
    planned = tl.groupby(SITE)[H100].max()
    annual = pd.read_csv(RESULTS / "annual.csv").set_index("year")
    summary = json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))
    refined = pd.read_csv(RESULTS / "stage_counts_refined.csv")
    schedule = pd.read_csv(RESULTS / "schedule_by_site.csv").set_index("site")
    source = pd.read_csv(BASE / "data_center_timelines.csv")
    end_2026 = tl[tl["Date"].dt.year <= 2026].groupby(SITE)[H100].max()
    pending = planned.sum() - actual.sum()
    added = annual.loc[2027:2030, "add_committed_h100e"].sum()
    building = stages[stages["stage_refined"].isin([MEP, CIVIL])]
    checks = []

    def check(label, value, expected):
        passed = (np.isclose(value, expected, rtol=1e-10, atol=1e-6)
                  if isinstance(expected, float) else value == expected)
        checks.append(dict(check=label, passed=bool(passed), detail=value, expect=expected))

    check("时间线行数", len(tl), 567)
    check("两表匹配的唯一站点", len(dc), 95)
    check("重复站点日期", int(tl.duplicated([SITE, "Date"]).sum()), 0)
    check("历史记录", len(hist), 469)
    check("冻结日后排期", len(tl) - len(hist), 98)
    check("历史 H100e 缺失", int(hist[H100].isna().sum()), 3)
    check("逐站快照与历史最高值一致", int((snap.sub(actual).abs() < 1e-6).sum()), 95)
    check("历史最高值不超过规划", int((actual <= planned).sum()), 95)
    check("首个正值记录", int(rows["is_first_operational"].sum()), 74)
    check("台账站点、日期及排期标记逐行匹配原始文件",
          int(((rows["site"] == source[SITE]) & (rows["date"] == source["Date"]) &
               (rows["is_projection"] == (pd.to_datetime(source["Date"]) > CUTOFF))).sum()), len(source))
    check("零投运站点判读覆盖", len(states), 21)
    check("在建零投运站点", len(building), 19)
    check("阶段表与原始记录复算一致",
          refined.round(8).equals(capacities(stages, "stage_refined").round(8)), True)
    check("规划设施总功率 MW", summary["planned_power_mw_total"], float(tl.groupby(SITE)[MW].max().sum()))
    check("已投运设施总功率 MW", summary["actual_power_mw_total"], float(hist.groupby(SITE)[MW].max().sum()))
    check("年度表历史终值", float(annual.at[2026, "cum_actual_h100e"]), float(actual.sum()))
    check("年度表规划终值", float(annual.at[2030, "cum_committed_h100e"]), float(planned.sum()))
    check("2027–2030 差分合计", float(added), float(planned.sum() - end_2026.sum()))
    check("2026 年剩余排期与后四年增量合计", float(annual.at[2026, "gap_h100e"] + added), float(pending))
    check("摘要的电力章节输入", summary["committed_add_2027_2030"], float(added))
    by_site = schedule.filter(regex="^(remaining|add)_").sum(axis=1)
    check("逐站排期合计等于该站未投运容量",
          int((by_site.sub(planned - actual).abs() < 1e-6).sum()), 95)
    for y in range(2027, 2031):
        check(f"{y} 年逐站增量与年度表一致", float(schedule[f"add_{y}"].sum()),
              float(annual.at[y, "add_committed_h100e"]))
    failed = [c["check"] for c in checks if not c["passed"]]
    inputs = [BASE / "data_center_timelines.csv", BASE / "data_centers.csv", REVIEW]
    doc = {
        "cutoff": str(CUTOFF.date()),
        "inputs": {p.name: {"md5": hashlib.md5(p.read_bytes()).hexdigest(),
                             "rows": len(pd.read_csv(p))} for p in inputs},
        "state_classification_review": {
            "reviewed": len(states), "coarse_agree": int(states["coarse_agree"].sum()),
            "building_share_of_plan": float(building["planned_h100e"].sum() / planned.sum()),
            "building_share_of_gap": float(building["planned_h100e"].sum() / pending),
        },
        "checks": checks,
        "summary": {"passed": len(checks) - len(failed), "failed": len(failed), "failed_names": failed},
    }
    (RESULTS / "audit.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if failed:
        raise SystemExit("未通过：" + "、".join(failed))
    print(f"审计通过 {len(checks)} 项，逐行核对 {len(rows)} 条记录。")


def main():
    tl, dc = load()
    stages, review = review_stages(tl, site_metrics(tl, dc))
    rows = row_audit(tl, stages)
    states = state_audit(tl, stages, review)
    units = caliber(tl)
    write_csv(rows, "row_audit.csv")
    write_csv(states, "state_audit.csv")
    write_csv(units, "caliber_comparison.csv")
    write_csv(definitions(tl, stages, units), "definition_sensitivity.csv")
    write_csv(cutoff_sensitivity(tl), "cutoff_sensitivity.csv")
    audit(tl, dc, stages, rows, states)


if __name__ == "__main__":
    main()
