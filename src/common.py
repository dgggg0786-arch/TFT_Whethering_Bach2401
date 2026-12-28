"""Helper dùng chung: hằng số giao thức, VN_AQI, dữ liệu, metrics, đánh giá.

Mọi file train_*.py import từ đây để tránh trùng lặp giữa các vòng.
Giao thức hiện hành (vòng 4): 5 thành phố, encoder 168h -> decoder 72h,
known-future = lịch + fc_* previous_day3, split train <=2025-06-30,
validation 2025-07-01..2025-12-31, test từ 2026-01-01, gốc cách 6 giờ.
Phần *_v2 giữ giao thức 2 thành phố vòng 2 cho ARIMA/iTransformer/baseline.
"""
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)
TARGETS = ["pm2_5", "pm10", "ozone"]
HORIZONS = [24, 48, 72]
CITIES = ["HaNoi", "HoChiMinh", "DaNang", "HaiPhong", "CanTho"]
MAIN_CITIES = ["HaNoi", "HoChiMinh"]
SEED = 42
V1_VALIDATION_MAE = 17.700
TRAIN_END, VAL_END = "2025-06-30 23:00", "2025-12-31 23:00"
TEST_COMPARE_END = "2026-12-09 23:00"  # khoảng test cũ vòng 2/3 để so sánh được
CORE_VARS = TARGETS + ["nitrogen_dioxide", "sulphur_dioxide", "carbon_monoxide",
                       "dust", "aerosol_optical_depth", "uv_index",
                       "temperature_2m", "relative_humidity_2m", "dew_point_2m",
                       "surface_pressure", "cloud_cover", "wind_speed_10m",
                       "wind_dir_sin", "wind_dir_cos", "wind_gusts_10m",
                       "precipitation", "shortwave_radiation"]
FC_VARS = ["fc_temperature_2m", "fc_relative_humidity_2m", "fc_dew_point_2m",
           "fc_surface_pressure", "fc_cloud_cover", "fc_wind_speed_10m",
           "fc_wind_dir_sin", "fc_wind_dir_cos", "fc_wind_gusts_10m",
           "fc_precipitation", "fc_shortwave_radiation"]
FEATURES = TARGETS + ["nitrogen_dioxide", "sulphur_dioxide", "carbon_monoxide", "dust",
                      "aerosol_optical_depth", "uv_index", "temperature_2m",
                      "relative_humidity_2m", "dew_point_2m", "surface_pressure",
                      "cloud_cover", "wind_speed_10m", "wind_dir_sin", "wind_dir_cos",
                      "wind_gusts_10m", "precipitation", "shortwave_radiation",
                      "hour_sin", "hour_cos", "dow_sin", "dow_cos", "is_weekend"]
CITIES_V2 = ["HaNoi", "HoChiMinh"]
TRAIN_END_POS = 21886
VAL_END_POS = 26302
N_POS = 34535
VAL_END = "2025-12-31 23:00"


# ------------------------------------------------------------------ VN_AQI
I_LEVELS = np.array([0, 50, 100, 150, 200, 300, 400, 500], dtype=float)

# Bảng 2, Quyết định 1459/QĐ-TCMT — mốc BP_i (µg/m³) ứng với I_LEVELS
BREAKPOINTS = {
    "pm2_5":            [0, 25, 50, 80, 150, 250, 350, 500],
    "pm10":             [0, 50, 150, 250, 350, 420, 500, 600],
    "ozone":            [0, 160, 200, 300, 400, 800, 1000, 1200],   # O3 trung bình 1h
    "nitrogen_dioxide": [0, 100, 200, 700, 1200, 2350, 3100, 3850],
    "sulphur_dioxide":  [0, 125, 350, 550, 800, 1600, 2100, 2630],
    "carbon_monoxide":  [0, 10000, 30000, 45000, 60000, 90000, 120000, 150000],
}

LEVELS = [
    (50, "Tốt"), (100, "Trung bình"), (150, "Kém"),
    (200, "Xấu"), (300, "Rất xấu"), (500, "Nguy hại"),
]


def sub_aqi(concentration, pollutant: str):
    """Nội suy tuyến tính: AQIx = (I[i+1]-I[i])/(BP[i+1]-BP[i]) * (C-BP[i]) + I[i]."""
    bp = np.asarray(BREAKPOINTS[pollutant], dtype=float)
    c = np.asarray(concentration, dtype=float)
    out = np.interp(c, bp, I_LEVELS)          # ngoài khoảng cuối -> chặn ở 500
    out = np.where(np.isnan(c), np.nan, out)
    return out


def nowcast(series: pd.Series, window: int = 12) -> pd.Series:
    """NowCast cho PM: w* = Cmin/Cmax (12h gần nhất); w = 0.5 nếu w* <= 0.5, ngược lại w = w*.
    NowCast = sum(w^(i-1) * c_i) / sum(w^(i-1)), i=1 là giờ hiện tại.
    Chỉ tính khi có ít nhất 2 trong 3 giờ gần nhất; giờ thiếu dữ liệu lấy trọng số 0.
    """
    values = series.to_numpy(dtype=float)
    n = len(values)
    result = np.full(n, np.nan)
    for t in range(n):
        hist = values[max(0, t - window + 1): t + 1][::-1]  # c1 = hiện tại
        recent = hist[:3]
        if np.sum(~np.isnan(recent)) < 2:
            continue
        valid = ~np.isnan(hist)
        if valid.sum() == 0:
            continue
        cmin, cmax = np.nanmin(hist), np.nanmax(hist)
        w_star = (cmin / cmax) if cmax > 0 else 1.0
        w = 0.5 if w_star <= 0.5 else w_star
        weights = np.where(valid, w ** np.arange(len(hist)), 0.0)
        result[t] = np.nansum(weights * np.where(valid, hist, 0.0)) / weights.sum()
    return pd.Series(result, index=series.index)


def add_vn_aqi(df: pd.DataFrame) -> pd.DataFrame:
    """Thêm cột nowcast, aqi_<chất>, vn_aqi, vn_aqi_level, dominant_pollutant.
    df phải đã sắp xếp theo city, timestamp và có đủ 6 cột chất ô nhiễm.
    """
    df = df.copy()
    parts = []
    for _, g in df.groupby("city", sort=False):
        g = g.sort_values("timestamp").copy()
        g["nowcast_pm2_5"] = nowcast(g["pm2_5"])
        g["nowcast_pm10"] = nowcast(g["pm10"])
        g["aqi_pm2_5"] = sub_aqi(g["nowcast_pm2_5"], "pm2_5")
        g["aqi_pm10"] = sub_aqi(g["nowcast_pm10"], "pm10")
        for col in ["ozone", "nitrogen_dioxide", "sulphur_dioxide", "carbon_monoxide"]:
            g[f"aqi_{col}"] = sub_aqi(g[col], col)
        aqi_cols = [f"aqi_{c}" for c in BREAKPOINTS]
        g["vn_aqi"] = g[aqi_cols].max(axis=1).round()
        g["dominant_pollutant"] = g[aqi_cols].idxmax(axis=1).str.replace("aqi_", "", regex=False)
        g["vn_aqi_level"] = pd.cut(
            g["vn_aqi"], bins=[-1, 50, 100, 150, 200, 300, 500],
            labels=[label for _, label in LEVELS],
        ).astype(object)
        parts.append(g)
    return pd.concat(parts, ignore_index=True).sort_values(["city", "timestamp"]).reset_index(drop=True)


def nowcast_from_history(history: np.ndarray, future: np.ndarray) -> np.ndarray:
    """NowCast tại từng bước tương lai: history = 11 giá trị quan trắc cuối trước gốc,
    future = chuỗi dự báo q50. Trả mảng len(future)."""
    seq = np.concatenate([history, future])
    out = np.empty(len(future))
    for i in range(len(future)):
        window = seq[i + len(history) - 11: i + len(history) + 1][::-1]  # c1 hiện tại
        cmin, cmax = window.min(), window.max()
        w_star = cmin / cmax if cmax > 0 else 1.0
        w = 0.5 if w_star <= 0.5 else w_star
        weights = w ** np.arange(12)
        out[i] = np.sum(weights * window) / weights.sum()
    return out


def forecast_vn_aqi(preds_q50: dict, pm_history: dict) -> np.ndarray:
    """VN_AQI dự báo từ 3 chất (cận dưới của VN_AQI 6 chất). preds_q50: target->(72,)."""
    nc25 = nowcast_from_history(pm_history["pm2_5"], preds_q50["pm2_5"])
    nc10 = nowcast_from_history(pm_history["pm10"], preds_q50["pm10"])
    aqi = np.maximum(np.maximum(sub_aqi(nc25, "pm2_5"), sub_aqi(nc10, "pm10")),
                     sub_aqi(preds_q50["ozone"], "ozone"))
    dominant = np.array(["pm2_5", "pm10", "ozone"])[
        np.argmax(np.vstack([sub_aqi(nc25, "pm2_5"), sub_aqi(nc10, "pm10"),
                             sub_aqi(preds_q50["ozone"], "ozone")]), axis=0)]
    return np.round(aqi), dominant


def aqi_level(aqi):
    return pd.cut(aqi, bins=[-1, 50, 100, 150, 200, 300, 500],
                  labels=["Tốt", "Trung bình", "Kém", "Xấu", "Rất xấu", "Nguy hại"])


# ------------------------------------------------------------------ dữ liệu/metrics vòng 4
def log(*a):
    print(*a, flush=True)


def load_raw() -> pd.DataFrame:
    df = pd.read_csv(ROOT / "data" / "air_quality_5cities_hourly.csv",
                     parse_dates=["timestamp"])
    return df.sort_values(["city", "time_idx"]).reset_index(drop=True)


def split_positions(df):
    """time_idx cuối train/validation và số giờ mỗi thành phố (mọi thành phố cùng lưới)."""
    g = df[df.city == CITIES[0]].sort_values("time_idx")
    train_end = int(g.loc[g.timestamp <= TRAIN_END, "time_idx"].max())
    val_end = int(g.loc[g.timestamp <= VAL_END, "time_idx"].max())
    return train_end, val_end, int(g.time_idx.max()) + 1


def eval_starts(df, split, stride=6):
    train_end, val_end, n = split_positions(df)
    if split == "validation":
        return list(range(train_end + 1, val_end - 71, stride))
    # test so sánh giữ khoảng cũ đến 2026-12-09 dù dữ liệu kéo dài hơn
    g = df[df.city == CITIES[0]].sort_values("time_idx")
    compare_end = int(g.loc[g.timestamp <= TEST_COMPARE_END, "time_idx"].max())
    return list(range(val_end + 1, min(n, compare_end + 1) - 71, stride))


def point_metrics(true, pred):
    err = pred - true
    return dict(n=len(true), MAE=np.abs(err).mean(), RMSE=np.sqrt((err ** 2).mean()),
                MAPE_pct=(np.abs(err) / np.clip(true, 1, None)).mean() * 100,
                sMAPE_pct=(2 * np.abs(err) / np.clip(np.abs(true) + np.abs(pred), 1e-9, None)).mean() * 100,
                bias=err.mean())


def metrics_from_preds(model, split, preds, actuals, cities):
    rows = []
    for ti, t in enumerate(TARGETS):
        for city in CITIES:
            m = cities == city
            if not m.any():
                continue
            for h in HORIZONS:
                rows.append(dict(model=model, split=split, city=city, target=t,
                                 horizon_h=int(h),
                                 **point_metrics(actuals[m, h - 1, ti], preds[m, h - 1, ti])))
    return pd.DataFrame(rows)


def actuals_for(df, split, stride=6):
    starts = eval_starts(df, split, stride)
    cities, acts, starts_arr = [], [], []
    for city in CITIES:
        vals = df[df.city == city].sort_values("time_idx")[TARGETS].to_numpy()
        for s in starts:
            acts.append(vals[s:s + 72]); cities.append(city); starts_arr.append(s)
    return np.array(acts), np.array(cities), np.array(starts_arr)


def save_preds(model, split, preds, cities, starts, quantiles=None):
    payload = dict(preds=preds, cities=cities, starts=starts)
    if quantiles is not None:
        payload["quantiles"] = quantiles
    np.savez_compressed(RESULTS / f"preds_{model}_{split}_v4.npz", **payload)


def load_preds(model, split):
    return np.load(RESULTS / f"preds_{model}_{split}_v4.npz", allow_pickle=True)


def mae_mean(metrics_df, model, split="validation", cities=MAIN_CITIES):
    sub = metrics_df[(metrics_df.model == model) & (metrics_df.split == split)
                     & (metrics_df.horizon_h.isin(HORIZONS)) & (metrics_df.city.isin(cities))]
    return float(sub["MAE"].mean()) if len(sub) else float("nan")


def vn_aqi_eval(df, model, preds, cities, starts):
    series = {c: df[df.city == c].sort_values("time_idx") for c in CITIES}
    records = []
    for i in range(len(cities)):
        city, s = cities[i], int(starts[i])
        g = series[city]
        history = {"pm2_5": g["pm2_5"].to_numpy()[s - 11:s],
                   "pm10": g["pm10"].to_numpy()[s - 11:s]}
        pred_q50 = {t: np.clip(preds[i, :, ti], 0, None) for ti, t in enumerate(TARGETS)}
        aqi_pred, _ = forecast_vn_aqi(pred_q50, history)
        true_aqi = g["vn_aqi"].to_numpy()
        for h in HORIZONS:
            records.append(dict(model=model, city=city, horizon_h=int(h),
                                aqi_true=float(true_aqi[s + h - 1]),
                                aqi_pred=float(aqi_pred[h - 1])))
    rec = pd.DataFrame(records)
    rec.to_csv(RESULTS / f"vn_aqi_{model}_test_predictions_v4.csv", index=False)
    rows = []
    groups = list(rec.groupby(["city", "horizon_h"]))
    groups += [(("ALL_MAIN", 0), rec[rec.city.isin(MAIN_CITIES)]), (("ALL", 0), rec)]
    for (city, h), g in groups:
        lt = pd.cut(g["aqi_true"], [-1, 50, 100, 150, 200, 300, 500]).astype(str)
        lp = pd.cut(g["aqi_pred"], [-1, 50, 100, 150, 200, 300, 500]).astype(str)
        row = dict(model=model, city=city, horizon_h=int(h), n=len(g),
                   level_accuracy_pct=(lt == lp).mean() * 100,
                   aqi_mae=(g["aqi_pred"] - g["aqi_true"]).abs().mean(),
                   aqi_bias=(g["aqi_pred"] - g["aqi_true"]).mean())
        for thr in (101, 151):
            tp = int(((g["aqi_pred"] >= thr) & (g["aqi_true"] >= thr)).sum())
            fp = int(((g["aqi_pred"] >= thr) & (g["aqi_true"] < thr)).sum())
            fn = int(((g["aqi_pred"] < thr) & (g["aqi_true"] >= thr)).sum())
            row[f"alert{thr}_precision_pct"] = tp / (tp + fp) * 100 if tp + fp else np.nan
            row[f"alert{thr}_recall_pct"] = tp / (tp + fn) * 100 if tp + fn else np.nan
            row[f"alert{thr}_support"] = tp + fn
        rows.append(row)
    return pd.DataFrame(rows)


def data_note(df):
    train_end, val_end, n = split_positions(df)
    return dict(data_start=str(df.timestamp.min()), data_end=str(df.timestamp.max()),
                rows_per_city=n, cities=CITIES,
                decision="Dữ liệu từ 2024-01-01 theo quyết định người dùng; khoảng chung "
                         "hiệu dụng bắt đầu khi fc_* (previous_day3) đầy đủ mọi thành phố.",
                train_end_pos=train_end, val_end_pos=val_end,
                known_future="calendar + fc_* previous_day3 (phát hành 72h trước giờ đích)")


def md_table(df, cols, fmt=None):
    fmt = fmt or {}
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if c in fmt and pd.notna(v):
                cells.append(fmt[c].format(v))
            elif isinstance(v, float):
                cells.append(f"{v:.2f}" if pd.notna(v) else "—")
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


# ------------------------------------------------------------------ TFT model builder
def build_model(training, **hp):
    """TemporalFusionTransformer đa mục tiêu, quantile 0.1/0.5/0.9 (từ train_tft.py cũ)."""
    from pytorch_forecasting import TemporalFusionTransformer
    from pytorch_forecasting.metrics import MultiLoss, QuantileLoss
    return TemporalFusionTransformer.from_dataset(
        training,
        learning_rate=hp.get("learning_rate", 1e-3),
        hidden_size=hp.get("hidden_size", 64),
        attention_head_size=hp.get("attention_head_size", 4),
        dropout=hp.get("dropout", 0.1),
        hidden_continuous_size=hp.get("hidden_continuous_size", 32),
        lstm_layers=hp.get("lstm_layers", 1),
        output_size=[3] * len(TARGETS),
        loss=MultiLoss([QuantileLoss(quantiles=[0.1, 0.5, 0.9]) for _ in TARGETS]),
        log_interval=hp.get("log_interval", 50),
        logging_metrics=hp.get("logging_metrics", None),
        reduce_on_plateau_patience=4,
    )


# ------------------------------------------------------------------ giao thức vòng 2 (2 thành phố)
FEATURES_V2 = TARGETS + ["nitrogen_dioxide", "sulphur_dioxide", "carbon_monoxide", "dust",
                      "aerosol_optical_depth", "uv_index", "temperature_2m", "relative_humidity_2m",
                      "dew_point_2m", "surface_pressure", "cloud_cover", "wind_speed_10m",
                      "wind_dir_sin", "wind_dir_cos", "wind_gusts_10m", "precipitation",
                      "shortwave_radiation", "hour_sin", "hour_cos", "dow_sin", "dow_cos", "is_weekend"]


def load_raw_v2() -> pd.DataFrame:
    return pd.read_csv(ROOT / "data" / "air_quality_hanoi_hcmc_hourly.csv",
                       parse_dates=["timestamp"]).sort_values(["city", "time_idx"]).reset_index(drop=True)


def eval_starts_v2(split: str, stride: int = 6) -> list[int]:
    """Vị trí (time_idx) của giờ dự báo đầu tiên cho mỗi gốc đánh giá."""
    if split == "validation":
        return list(range(TRAIN_END_POS + 1, VAL_END_POS - 71, stride))
    return list(range(VAL_END_POS + 1, N_POS - 71, stride))


def metrics_from_preds_v2(model: str, split: str, preds: np.ndarray, actuals: np.ndarray,
                       cities: np.ndarray) -> pd.DataFrame:
    """preds/actuals: (n,72,3) theo TARGETS."""
    rows = []
    for ti, t in enumerate(TARGETS):
        for city in CITIES_V2:
            m = cities == city
            if not m.any():
                continue
            for h in HORIZONS:
                rows.append(dict(model=model, split=split, city=city, target=t, horizon_h=h,
                                 **point_metrics(actuals[m, h - 1, ti], preds[m, h - 1, ti])))
            for lo, hi in [(1, 24), (25, 48), (49, 72)]:
                rows.append(dict(model=model, split=split, city=city, target=t,
                                 horizon_h=f"block_{lo}-{hi}",
                                 **point_metrics(actuals[m, lo - 1:hi, ti].ravel(),
                                                 preds[m, lo - 1:hi, ti].ravel())))
    return pd.DataFrame(rows)


def actuals_for_v2(df: pd.DataFrame, split: str, stride: int = 6):
    starts = eval_starts_v2(split, stride)
    preds_cities, acts, starts_arr = [], [], []
    for city in CITIES_V2:
        g = df[df["city"] == city].sort_values("time_idx")
        vals = g[TARGETS].to_numpy()
        for s in starts:
            acts.append(vals[s:s + 72])
            preds_cities.append(city)
            starts_arr.append(s)
    return np.array(acts), np.array(preds_cities), np.array(starts_arr)


def baseline_preds_v2(df: pd.DataFrame, split: str, stride: int = 6):
    starts = eval_starts_v2(split, stride)
    out = {"persistence": [], "seasonal_naive_weekly": []}
    for city in CITIES_V2:
        g = df[df["city"] == city].sort_values("time_idx")
        vals = g[TARGETS].to_numpy()
        for s in starts:
            out["persistence"].append(np.repeat(vals[s - 1:s], 72, axis=0))
            out["seasonal_naive_weekly"].append(vals[s - 168:s - 96])
    return {k: np.array(v) for k, v in out.items()}


def save_preds_v2(model: str, split: str, preds: np.ndarray, cities: np.ndarray, starts: np.ndarray,
               quantiles: np.ndarray | None = None):
    payload = dict(preds=preds, cities=cities, starts=starts)
    if quantiles is not None:
        payload["quantiles"] = quantiles
    np.savez_compressed(RESULTS / f"preds_{model}_{split}_v2.npz", **payload)


def _window_arrays_v2(df: pd.DataFrame):
    """Chuẩn hóa fit trên train; target log1p. Trả dict city -> (X (T,F), Ylog (T,3), Y (T,3))."""
    train_mask = df["time_idx"] <= TRAIN_END_POS
    mu = df.loc[train_mask, FEATURES_V2].mean()
    sd = df.loc[train_mask, FEATURES_V2].std().replace(0, 1)
    ylog_all = np.log1p(df[TARGETS].clip(lower=0))
    y_mu = ylog_all[train_mask].mean()
    y_sd = ylog_all[train_mask].std()
    data = {}
    for city in CITIES_V2:
        g = df[df["city"] == city].sort_values("time_idx")
        x = ((g[FEATURES_V2] - mu) / sd).to_numpy(dtype=np.float32)
        city_onehot = np.tile(np.array([[1, 0]] if city == "HaNoi" else [[0, 1]], dtype=np.float32),
                              (len(g), 1))
        x = np.hstack([x, city_onehot])
        ylog = ((np.log1p(g[TARGETS].clip(lower=0)) - y_mu) / y_sd).to_numpy(dtype=np.float32)
        data[city] = (x, ylog, g[TARGETS].to_numpy(dtype=np.float32))
    return data, y_mu.to_numpy(), y_sd.to_numpy()


def _make_windows_v2(data, starts_by_city: dict):
    xs, ys = [], []
    for city, starts in starts_by_city.items():
        x, ylog, _ = data[city]
        for s in starts:
            xs.append(x[s - 168:s])
            ys.append(ylog[s:s + 72])
    return np.array(xs), np.array(ys)


def _train_neural_v2(model_name: str, build_fn, config: dict):
    import torch
    import torch.nn as nn
    torch.set_num_threads(4)
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    df = load_raw_v2()
    data, y_mu, y_sd = _window_arrays_v2(df)
    train_starts = list(range(168, TRAIN_END_POS - 71, 6))
    x_tr, y_tr = _make_windows_v2(data, {c: train_starts for c in CITIES_V2})
    val_starts = eval_starts_v2("validation", 24)
    x_val, y_val = _make_windows_v2(data, {c: val_starts for c in CITIES_V2})
    log(model_name, "train windows", len(x_tr), "val windows", len(x_val), "input", x_tr.shape)
    model = build_fn(x_tr.shape[2])
    n_params = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=config["lr"], weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, patience=2, factor=0.5)
    loss_fn = nn.MSELoss()
    x_tr_t, y_tr_t = torch.from_numpy(x_tr), torch.from_numpy(y_tr)
    x_val_t, y_val_t = torch.from_numpy(x_val), torch.from_numpy(y_val)
    bs = config["batch_size"]
    best_val, best_state, best_epoch, patience_left = np.inf, None, -1, config["patience"]
    history = []
    t0 = time.time()
    for epoch in range(config["max_epochs"]):
        model.train()
        perm = np.random.permutation(len(x_tr_t))
        tot, nb = 0.0, 0
        for i in range(0, len(perm), bs):
            idx = torch.from_numpy(perm[i:i + bs])
            opt.zero_grad()
            out = model(x_tr_t[idx])
            loss = loss_fn(out, y_tr_t[idx])
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            tot += float(loss) * len(idx); nb += len(idx)
        model.eval()
        with torch.no_grad():
            vtot = 0.0
            for i in range(0, len(x_val_t), 128):
                vtot += float(loss_fn(model(x_val_t[i:i + 128]), y_val_t[i:i + 128])) * len(x_val_t[i:i + 128])
            val_loss = vtot / len(x_val_t)
        sched.step(val_loss)
        history.append(dict(epoch=epoch, train_loss=tot / nb, val_loss=val_loss,
                            lr=opt.param_groups[0]["lr"]))
        log(f"{model_name} epoch {epoch} train {tot/nb:.4f} val {val_loss:.4f}")
        if val_loss < best_val - 1e-5:
            best_val, best_epoch, patience_left = val_loss, epoch, config["patience"]
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            patience_left -= 1
            if patience_left <= 0:
                break
    seconds = time.time() - t0
    model.load_state_dict(best_state)
    model.eval()
    ckpt = RESULTS / f"checkpoint_{model_name}_v2.pt"
    torch.save(dict(state_dict=best_state, config=config, best_epoch=best_epoch,
                    best_val_loss=best_val), ckpt)
    pd.DataFrame(history).to_csv(RESULTS / f"train_history_{model_name}_v2.csv", index=False)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        h = pd.DataFrame(history)
        fig, ax = plt.subplots(figsize=(8, 4.5))
        ax.plot(h["epoch"], h["train_loss"], marker="o", label="train")
        ax.plot(h["epoch"], h["val_loss"], marker="s", label="validation")
        ax.set_xlabel("epoch"); ax.set_ylabel("MSE (log1p, standardized)"); ax.legend(); ax.grid(alpha=.3)
        ax.set_title(f"{model_name} training history")
        fig.tight_layout(); fig.savefig(RESULTS / f"train_history_{model_name}_v2.png", dpi=150)
    except Exception as exc:
        log("plot failed", exc)

    def predict(split):
        starts = eval_starts_v2(split, 6)
        xs, _ = _make_windows_v2(data, {c: starts for c in CITIES_V2})
        cities = np.array([c for c in CITIES_V2 for _ in starts])
        starts_arr = np.array([s for c in CITIES_V2 for s in starts])
        outs = []
        with torch.no_grad():
            for i in range(0, len(xs), 128):
                outs.append(model(torch.from_numpy(xs[i:i + 128])).numpy())
        ylog_pred = np.concatenate(outs) * y_sd + y_mu
        preds = np.clip(np.expm1(ylog_pred), 0, None)
        actuals, _, _ = actuals_for_v2(df, split, 6)
        return preds, actuals, cities, starts_arr

    all_m = []
    for split in ["validation", "test"]:
        preds, actuals, cities, starts_arr = predict(split)
        save_preds_v2(model_name, split, preds, cities, starts_arr)
        all_m.append(metrics_from_preds_v2(model_name, split, preds, actuals, cities))
    pd.concat(all_m).to_csv(RESULTS / f"metrics_{model_name}_v2.csv", index=False)
    summary = dict(model=model_name, config=config, n_params=int(n_params),
                   train_seconds=seconds, best_epoch=best_epoch, best_val_loss=float(best_val),
                   epochs_run=len(history), checkpoint=str(ckpt),
                   train_windows=int(len(x_tr)), val_windows_earlystop=int(len(x_val)),
                   features=FEATURES_V2 + ["city_onehot"])
    (RESULTS / f"train_summary_{model_name}_v2.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    log(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
