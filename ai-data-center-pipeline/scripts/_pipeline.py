"""第 3 节共用的冻结日、站点指标和年度排期。"""
import pandas as pd

from _paths import BASE

CUTOFF = pd.Timestamp("2026-10-21")
SITE = "Data center"
H100 = "H100 equivalents"
ITMW = "IT power (MW)"
MW = "Power (MW)"
OPS = "Buildings operational"
DAYS_PER_MONTH = 30.44


def load(base=BASE):
    """保留原始行序供逐行核对。缺日期、重复键或站点不匹配时停止。"""
    tl = pd.read_csv(base / "data_center_timelines.csv")
    dc = pd.read_csv(base / "data_centers.csv")
    tl["Date"] = pd.to_datetime(tl["Date"], format="%Y-%m-%d", errors="raise")
    if tl[[SITE, "Date"]].isna().any().any() or tl.duplicated([SITE, "Date"]).any():
        raise ValueError("时间线的站点、日期组合必须完整且唯一")
    if not dc["Name"].is_unique or set(dc["Name"]) != set(tl[SITE]):
        raise ValueError("快照与时间线的站点必须一一对应")
    tl["is_projection"] = tl["Date"] > CUTOFF
    return tl, dc


def site_metrics(tl, dc):
    """站内先取窗口最大值。首次正值和观察跨度均只看历史记录。"""
    hist = tl[~tl["is_projection"]]
    future = tl[tl["is_projection"]].groupby(SITE)
    sites = tl.groupby(SITE)[H100].max().to_frame("planned_h100e")
    sites = sites.join(hist.groupby(SITE).agg(
        first_obs=("Date", "min"), last_obs=("Date", "max"),
        n_obs_actual=("Date", "size"), actual_h100e=(H100, "max"),
        power_mw_actual=(MW, "max"), it_power_mw_actual=(ITMW, "max"),
        buildings_actual=(OPS, "max")))
    if sites["actual_h100e"].isna().any() or (sites["planned_h100e"] <= 0).any():
        raise ValueError("须逐站核查缺失的历史容量或非正规划容量，不可按零投运计")
    sites["n_obs_projected"] = future.size().reindex(sites.index, fill_value=0)
    sites["last_projected_date"] = future["Date"].max()
    sites["first_op"] = hist[hist[H100] > 0].groupby(SITE)["Date"].min()
    sites["is_operational"] = sites["first_op"].notna()
    sites["span_months"] = (sites["last_obs"] - sites["first_obs"]).dt.days / DAYS_PER_MONTH
    sites["lag_months"] = (sites["first_op"] - sites["first_obs"]).dt.days / DAYS_PER_MONTH
    sites["pending_h100e"] = sites["planned_h100e"] - sites["actual_h100e"]
    sites["realization"] = sites["actual_h100e"] / sites["planned_h100e"]
    attrs = dc.set_index("Name")[["Owner", "Country"]].rename(columns=str.lower)
    sites = sites.join(attrs).rename_axis("site").reset_index()
    columns = ["site", "first_obs", "last_obs", "n_obs_actual", "n_obs_projected", "span_months",
               "first_op", "actual_h100e", "planned_h100e", "power_mw_actual", "it_power_mw_actual",
               "buildings_actual", "last_projected_date", "is_operational", "lag_months",
               "pending_h100e", "owner", "country", "realization"]
    return sites[columns].sort_values(["planned_h100e", "site"], ascending=[False, True])


def annual_by_site(tl, history_only=False):
    """在各站列中逐年保留历史最高值，首个有效值之前对合计贡献为零。"""
    years = tl["Date"].dt.year
    index = pd.RangeIndex(years.min(), years.max() + 1, name="year")
    rows = tl[~tl["is_projection"]] if history_only else tl
    values = rows.groupby([rows["Date"].dt.year, SITE])[H100].max().unstack()
    return values.reindex(index).fillna(0).cummax()


def annual_series(tl):
    """按站逐年结转最高累计量，再跨站求和、差分。冻结日后历史列仅作基准。"""
    actual = annual_by_site(tl, history_only=True).sum(axis=1)
    planned = annual_by_site(tl).sum(axis=1)
    return pd.DataFrame({
        "cum_actual_h100e": actual,
        "cum_committed_h100e": planned,
        "add_actual_h100e": actual.diff().fillna(actual),
        "add_committed_h100e": planned.diff().fillna(planned),
        "gap_h100e": planned - actual,
    }).reset_index()
