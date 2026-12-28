"""Baseline persistence + seasonal naive (mốc tham chiếu, giao thức vòng 2).

Chạy: python src/baselines.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import (  # noqa: E402
    CITIES_V2, RESULTS, actuals_for_v2, baseline_preds_v2, load_raw_v2,
    metrics_from_preds_v2, save_preds_v2,
)


def metrics(true: pd.Series, pred: pd.Series) -> dict:
    err = pred - true
    return {
        "MAE": err.abs().mean(),
        "RMSE": np.sqrt((err ** 2).mean()),
        "MAPE_%": (err.abs() / true.clip(lower=1)).mean() * 100,
        "sMAPE_%": (2 * err.abs() / (true.abs() + pred.abs()).clip(lower=1e-9)).mean() * 100,
    }


def stage_baselines():
    df = load_raw_v2()
    rows = []
    for split in ["validation", "test"]:
        actuals, cities, starts = actuals_for_v2(df, split, 6)
        for model, preds in baseline_preds_v2(df, split, 6).items():
            save_preds_v2(model, split, preds, cities, starts)
            rows.append(metrics_from_preds_v2(model, split, preds, actuals, cities))
    out = pd.concat(rows)
    out.to_csv(RESULTS / "metrics_baselines_v2.csv", index=False)
    print(out.groupby(["model", "split"])["MAE"].mean().round(3).to_string())


if __name__ == "__main__":
    stage_baselines()
