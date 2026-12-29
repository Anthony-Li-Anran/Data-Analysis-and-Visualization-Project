"""模块内的输入、结果表和插图路径。"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = Path(os.environ.get("DCP_BASE") or ROOT / "data")
REVIEW = ROOT / "data" / "state_review_manual.csv"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"


def write_csv(frame, name):
    RESULTS.mkdir(exist_ok=True)
    frame.to_csv(RESULTS / name, index=False, encoding="utf-8-sig")
