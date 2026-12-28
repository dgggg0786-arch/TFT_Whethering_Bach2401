"""ARIMA đơn biến từng thành phố x chất (giao thức vòng 2).

Chạy: python src/train_arima.py
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import (  # noqa: E402
    CITIES_V2, RESULTS, TARGETS, TRAIN_END_POS, _train_neural_v2,
    actuals_for_v2, eval_starts_v2, load_raw_v2, log, metrics_from_preds_v2,
    save_preds_v2,
)


def stage_arima():
    from statsmodels.tsa.arima.model import ARIMA
    df = load_raw_v2()
    orders, fits = [], {}
    t0 = time.time()
    for city in CITIES_V2:
        g = df[df["city"] == city].sort_values("time_idx")
        for target in TARGETS:
            series = g[target].to_numpy(dtype=float)
            train_series = series[:TRAIN_END_POS + 1]
            select_series = train_series[-6000:]
            best = None
            for p in range(0, 4):
                for d in (0, 1):
                    for q in range(0, 4):
                        if p == 0 and q == 0:
                            continue
                        try:
                            res = ARIMA(select_series, order=(p, d, q)).fit()
                            if best is None or res.aic < best[0]:
                                best = (float(res.aic), (p, d, q))
                        except Exception:
                            continue
            aic, order = best
            # fit lại trên toàn bộ train với order đã chọn
            res_full = ARIMA(train_series, order=order).fit()
            fits[(city, target)] = (order, res_full)
            orders.append(dict(city=city, target=target, order=str(order),
                               aic_select_6000h=aic, aic_full_train=float(res_full.aic),
                               params=json.dumps([round(float(v), 6) for v in res_full.params]),
                               param_names=json.dumps(list(res_full.param_names))))
            log("ARIMA", city, target, order, "aic", round(aic, 1))
    pd.DataFrame(orders).to_csv(RESULTS / "arima_orders_v2.csv", index=False)

    # Dự báo gốc thưa 24h: tham số cố định từ train, cập nhật trạng thái bằng dữ liệu
    # quan trắc tới gốc dự báo (res.apply trên chuỗi tới gốc, không refit).
    all_m = []
    for split in ["validation", "test"]:
        starts = eval_starts_v2(split, 24)
        preds = np.zeros((len(starts) * 2, 72, 3))
        cities, starts_arr = [], []
        row = 0
        for city in CITIES_V2:
            g = df[df["city"] == city].sort_values("time_idx")
            for s in starts:
                for ti, target in enumerate(TARGETS):
                    order, res_full = fits[(city, target)]
                    series = g[target].to_numpy(dtype=float)
                    applied = res_full.apply(series[:s], refit=False)
                    fc = np.asarray(applied.forecast(72), dtype=float)
                    preds[row, :, ti] = np.clip(fc, 0, None)
                cities.append(city); starts_arr.append(s); row += 1
            log("ARIMA predict", split, city, "done")
        cities, starts_arr = np.array(cities), np.array(starts_arr)
        save_preds_v2("arima", split, preds, cities, starts_arr)
        actuals, _, _ = actuals_for_v2(df, split, 24)
        all_m.append(metrics_from_preds_v2("arima", split, preds, actuals, cities))
    pd.concat(all_m).to_csv(RESULTS / "metrics_arima_v2.csv", index=False)
    summary = dict(model="arima", seconds=time.time() - t0,
                   note="order by AIC grid p,q in 0..3, d in 0..1 on last 6000h of train; "
                        "refit full train; forecast origins every 24h, fixed params, state updated to origin",
                   orders=orders)
    (RESULTS / "train_summary_arima_v2.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    log("ARIMA done", summary["seconds"])


if __name__ == "__main__":
    stage_arima()
