"""最小边界样例和报告数字的回归核对。"""
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from _pipeline import CUTOFF, H100, ITMW, MW, SITE, annual_series, load, site_metrics
from _stage import BUILD, review_stages


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tl, self.dc = load()

    def test_cutoff_and_dates(self):
        """冻结日包含在历史窗口。重复键、无效日期不能静默通过。"""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            pd.DataFrame({"Name": ["A"]}).to_csv(folder / "data_centers.csv", index=False)
            path = folder / "data_center_timelines.csv"
            for date in ["2026-10-22", "2026-10-21", None, "bad"]:
                pd.DataFrame({SITE: ["A", "A"], "Date": ["2026-10-21", date]}).to_csv(path, index=False)
                if date == "2026-10-22":
                    self.assertEqual(load(folder)[0]["is_projection"].tolist(), [False, True])
                else:
                    with self.assertRaises(ValueError):
                        load(folder)

    def test_carry_forward(self):
        """同年缺值和排期并存，次年缺行，后续数值回落。"""
        tl = pd.DataFrame({
            SITE: ["A", "B", "A", "A", "A"],
            "Date": pd.to_datetime(["2025-12-31", "2025-12-31", "2026-06-01",
                                    "2026-12-31", "2028-01-01"]),
            H100: [4, 3, None, 8, 6],
        })
        tl["is_projection"] = tl["Date"] > CUTOFF
        years = annual_series(tl)
        self.assertEqual(years["cum_actual_h100e"].tolist(), [7, 7, 7, 7])
        self.assertEqual(years["cum_committed_h100e"].tolist(), [7, 11, 11, 11])
        self.assertEqual(years["add_committed_h100e"].tolist(), [7, 4, 0, 0])

    def test_unknown_capacity_is_not_zero(self):
        tl = self.tl.copy()
        tl.loc[(tl[SITE] == "Colossus 2") & ~tl["is_projection"], H100] = None
        with self.assertRaises(ValueError):
            site_metrics(tl, self.dc)

    def test_order_and_review_coverage(self):
        original = site_metrics(self.tl, self.dc)
        shuffled = self.tl.sample(frac=1, random_state=7)
        pd.testing.assert_frame_equal(site_metrics(shuffled, self.dc), original)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "incomplete.csv"
            path.write_text("site,manual_stage\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                review_stages(self.tl, original, path)

    def test_report(self):
        site = site_metrics(self.tl, self.dc)
        stages, _ = review_stages(self.tl, site)
        actual = site["actual_h100e"].sum()
        self.assertAlmostEqual(actual / site["planned_h100e"].sum(), .21967, places=5)
        self.assertAlmostEqual(actual / site.loc[site["is_operational"], "planned_h100e"].sum(),
                               .50847, places=5)
        self.assertEqual((site.head(18)["actual_h100e"] == 0).sum(), 11)
        self.assertEqual((site["lag_months"] == 0).sum(), 4)
        # 单独截断原始记录核对 2028 年份额，不依赖年度结转实现。
        def peak(year):
            return self.tl[self.tl["Date"].dt.year <= year].groupby(SITE)[H100].max()
        delta = peak(2028) - peak(2027)
        building = delta.loc[stages.loc[stages["stage"] == BUILD, "site"]]
        self.assertEqual((building > 0).sum(), 10)
        self.assertAlmostEqual(building.sum() / delta.sum(), .7663, places=4)

    def test_historical_power_sample(self):
        valid = self.tl[~self.tl["is_projection"] & (self.tl[[H100, MW, ITMW]] > 0).all(axis=1)]
        self.assertEqual((len(valid), valid[SITE].nunique()), (261, 74))


if __name__ == "__main__":
    unittest.main()
