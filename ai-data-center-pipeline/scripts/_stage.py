"""按历史容量和施工记录划分站点阶段。"""
import re

import pandas as pd

from _paths import REVIEW
from _pipeline import H100, ITMW, OPS, SITE

NO_PLAN = "已投运（无后续排期）"
PARTIAL = "部分投运"
BUILD = "在建"
EARLY = "前期/土地平整"
MEP = "在建（机电安装）"
CIVIL = "在建（土建阶段）"
BUILD_KW = ("construct", "foundation", "steel", "roof", "shell", "chiller",
            "cooling", "generator", "building", "permit", "land clearing",
            "excavat", "concrete", "grading", "earthwork", "pad")
EARLY_RE = re.compile(r"^\s*land clearing|first signs of development", re.I)


def keywords(text):
    return "|".join(k for k in BUILD_KW if k in str(text).lower())


def classify(hist, plan):
    """hist 按日期升序，文本只用于零投运站的粗分。"""
    actual = hist[H100].max()
    if actual > 0:
        return PARTIAL if actual < plan else NO_PLAN
    text = str(hist["Construction status"].iloc[-1])
    if hist[ITMW].max() > 0 or hist[OPS].max() > 0:
        return BUILD
    if EARLY_RE.search(text):
        return EARLY
    if keywords(text):
        return BUILD
    raise ValueError("建设状态需核查：" + hist[SITE].iloc[-1])


def review_stages(tl, site, review_path=REVIEW):
    hist = tl[~tl["is_projection"]].sort_values("Date")
    plans = site.set_index("site")["planned_h100e"]
    stages = {name: classify(rows, plans[name]) for name, rows in hist.groupby(SITE)}
    review = pd.read_csv(review_path).set_index("site")
    zero = set(site.loc[~site["is_operational"], "site"])
    if (not review.index.is_unique or set(review.index) != zero
            or not review["manual_stage"].isin([MEP, CIVIL, EARLY]).all()):
        raise ValueError("判读表须恰好覆盖全部零投运站点，且阶段标签有效")
    out = site.rename(columns={"realization": "delivery"}).copy()
    out["has_projection"] = out["n_obs_projected"] > 0
    out["stage"] = out["site"].map(stages)
    out["stage_refined"] = out["site"].map(review["manual_stage"]).fillna(out["stage"])
    out["owner_clean"] = (out["owner"].str.replace(r"\s*#\w+", "", regex=True)
                          .str.strip().fillna("未披露").replace("SpaceXAI", "xAI/SpaceX"))
    return out, review


def capacities(site, key):
    groups = site.groupby(key)
    result = groups.agg(站点数=("site", "size"), 承诺容量_M=("planned_h100e", "sum"),
                        已投运_M=("actual_h100e", "sum"))
    result[["承诺容量_M", "已投运_M"]] /= 1e6
    if key == "owner_clean":
        result["兑现率"] = result["已投运_M"] / result["承诺容量_M"]
        return result.sort_values("承诺容量_M", ascending=False).reset_index()
    result["观察跨度中位月"] = groups["span_months"].median()
    result["容量占比"] = result["承诺容量_M"] / result["承诺容量_M"].sum()
    order = [NO_PLAN, PARTIAL, BUILD, MEP, CIVIL, EARLY]
    return result.loc[[s for s in order if s in result.index]].reset_index()
