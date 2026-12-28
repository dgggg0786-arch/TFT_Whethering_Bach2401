"""Inference TFT v4 theo giờ, không train lại.

Kéo Open-Meteo mới nhất cho 5 thành phố, dựng encoder 168 giờ +
decoder 72 giờ với fc_* previous_day3 đúng giao thức vòng 4, chạy
checkpoint TFT v4 trên CPU và xuất app/forecast.json + app/forecast.csv.

Chạy local:
    python src/inference_hourly.py
    python src/inference_hourly.py --force   # ghi lại kể cả cùng mốc dữ liệu

Nguồn dữ liệu đầu vào (cùng nhà cung cấp Open-Meteo):
  - Air Quality API (CAMS): 9 biến ô nhiễm/khí quyển của encoder.
  - Weather Forecast API: 10 biến khí tượng của encoder (giờ gần nhất;
    bản train dùng ERA5 lịch sử, bản live dùng số liệu mô hình thời tiết
    mới nhất của cùng nhà cung cấp).
  - Previous Runs API previous_day3: fc_* cho encoder + decoder, đúng
    biến known-future đã train (phát hành 72 giờ trước giờ đích).

Dự báo PM2.5/PM10/O3 là đầu ra TFT. VN_AQI dự báo tính từ 3 chất này
(cận dưới của VN_AQI 6 chất); VN_AQI "hiện tại" tính đủ 6 chất từ dữ
liệu đầu vào. Không gọi số CAMS đầu vào là dự báo TFT.
"""
import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
import warnings
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import (  # noqa: E402
    CORE_VARS, FC_VARS, ROOT, TARGETS, add_vn_aqi, aqi_level, forecast_vn_aqi,
)

warnings.filterwarnings("ignore", category=DeprecationWarning)
TZ = ZoneInfo("Asia/Ho_Chi_Minh")
CITIES = {
    "HaNoi": ("Hà Nội", 21.0285, 105.8542),
    "HoChiMinh": ("TP.HCM", 10.8231, 106.6297),
    "DaNang": ("Đà Nẵng", 16.0544, 108.2022),
    "HaiPhong": ("Hải Phòng", 20.8449, 106.6881),
    "CanTho": ("Cần Thơ", 10.0452, 105.7469),
}
POLLUTANTS = ["pm2_5", "pm10", "ozone", "nitrogen_dioxide", "sulphur_dioxide",
              "carbon_monoxide", "dust", "aerosol_optical_depth", "uv_index"]
WEATHER = ["temperature_2m", "relative_humidity_2m", "dew_point_2m",
           "surface_pressure", "cloud_cover", "wind_speed_10m",
           "wind_direction_10m", "wind_gusts_10m", "precipitation",
           "shortwave_radiation"]
ENCODER_H, DECODER_H = 168, 72
# time_idx gốc của dataset train: 2024-01-21 20:00 = 0 (khoảng chung vòng 4)
TIME_IDX_EPOCH = pd.Timestamp("2024-01-21 20:00")
CHECKPOINT = ROOT / "model" / "tft-v4-epoch=00-val_loss=27.3993.ckpt"
FALLBACK_CHECKPOINT = (ROOT / "results" / "checkpoints_v4"
                       / "tft-v4-epoch=00-val_loss=27.3993.ckpt")


def fetch(base_url, lat, lon, variables, past_days, forecast_days, rename=None):
    params = {"latitude": lat, "longitude": lon, "hourly": ",".join(variables),
              "past_days": past_days, "forecast_days": forecast_days,
              "timezone": "Asia/Ho_Chi_Minh"}
    url = base_url + "?" + urllib.parse.urlencode(params)
    last_exc = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            break
        except Exception as exc:  # mạng/API lỗi tạm thời: thử lại có chờ
            last_exc = exc
            time.sleep(5 * (attempt + 1))
    else:
        raise RuntimeError(f"Không tải được {base_url}: {last_exc}")
    hourly = payload["hourly"]
    df = pd.DataFrame({"timestamp": pd.to_datetime(hourly["time"])})
    for var in variables:
        out = (rename or {}).get(var, var)
        df[out] = pd.to_numeric(pd.Series(hourly.get(var, [None] * len(df))),
                                errors="coerce")
    return df


def fetch_city(city, lat, lon):
    aq = fetch("https://air-quality-api.open-meteo.com/v1/air-quality",
               lat, lon, POLLUTANTS, past_days=12, forecast_days=2)
    wx = fetch("https://api.open-meteo.com/v1/forecast",
               lat, lon, WEATHER, past_days=12, forecast_days=2)
    fc_req = [f"{v}_previous_day3" for v in WEATHER]
    fc = fetch("https://previous-runs-api.open-meteo.com/v1/forecast",
               lat, lon, fc_req, past_days=12, forecast_days=5,
               rename={f"{v}_previous_day3": f"fc_{v}" for v in WEATHER})
    df = aq.merge(wx, on="timestamp", how="outer").merge(fc, on="timestamp", how="outer")
    df = df.drop_duplicates("timestamp").sort_values("timestamp")
    full = pd.date_range(df["timestamp"].min(), df["timestamp"].max(), freq="h")
    df = df.set_index("timestamp").reindex(full).rename_axis("timestamp").reset_index()
    df["city"] = city
    df["latitude"], df["longitude"] = lat, lon
    df["wind_dir_sin"] = np.sin(np.deg2rad(df["wind_direction_10m"]))
    df["wind_dir_cos"] = np.cos(np.deg2rad(df["wind_direction_10m"]))
    df["fc_wind_dir_sin"] = np.sin(np.deg2rad(df["fc_wind_direction_10m"]))
    df["fc_wind_dir_cos"] = np.cos(np.deg2rad(df["fc_wind_direction_10m"]))
    return df


def add_calendar(df):
    ts = df["timestamp"]
    df["hour"] = ts.dt.hour.astype(str)
    df["day_of_week"] = ts.dt.dayofweek.astype(str)
    df["month"] = ts.dt.month.astype(str)
    df["is_weekend"] = (ts.dt.dayofweek >= 5).astype(int)
    df["hour_sin"] = np.sin(2 * np.pi * ts.dt.hour / 24)
    df["hour_cos"] = np.cos(2 * np.pi * ts.dt.hour / 24)
    df["dow_sin"] = np.sin(2 * np.pi * ts.dt.dayofweek / 7)
    df["dow_cos"] = np.cos(2 * np.pi * ts.dt.dayofweek / 7)
    df["time_idx"] = ((ts - TIME_IDX_EPOCH).dt.total_seconds() // 3600).astype(int)
    return df


def choose_origin(frames):
    """Mốc gốc mới nhất mà mọi thành phố đủ encoder + fc decoder.

    Chỉ lấy giờ đã qua (giờ hiện tại chưa trọn), lùi tối đa 72 giờ.
    Thiếu lẻ tẻ <=3 giờ liên tiếp được nội suy và ghi số ô đã điền.
    """
    now_vn = datetime.now(TZ).replace(tzinfo=None, minute=0, second=0, microsecond=0)
    latest = now_vn - pd.Timedelta(hours=1)
    for back in range(73):
        origin = latest - pd.Timedelta(hours=back)
        window_start = origin - pd.Timedelta(hours=ENCODER_H - 1)
        window_end = origin + pd.Timedelta(hours=DECODER_H)
        ok, filled = True, {}
        for city, df in frames.items():
            w = df[(df.timestamp >= window_start) & (df.timestamp <= window_end)].copy()
            if len(w) != ENCODER_H + DECODER_H:
                ok = False
                break
            enc = w[w.timestamp <= origin]
            need_enc = [c for c in CORE_VARS if c not in ("wind_dir_sin", "wind_dir_cos")]
            missing = int(enc[need_enc].isna().sum().sum() + w[FC_VARS].isna().sum().sum())
            filled[city] = missing
            # chỉ chấp nhận thiếu lẻ tẻ, nội suy được trong giới hạn 3 giờ
            probe = w.copy()
            probe.loc[probe.timestamp <= origin, need_enc] = probe.loc[
                probe.timestamp <= origin, need_enc].interpolate(
                limit=3, limit_direction="both")
            probe[FC_VARS] = probe[FC_VARS].interpolate(
                limit=3, limit_direction="both")
            if (probe.loc[probe.timestamp <= origin, need_enc].isna().any().any()
                    or probe[FC_VARS].isna().any().any()):
                ok = False
                break
        if ok:
            return origin, filled
    raise RuntimeError("Không tìm được mốc gốc đủ dữ liệu trong 72 giờ gần nhất")


def build_window(frames, origin):
    """240 hàng/thành phố: 168 encoder quan trắc + 72 decoder known-future."""
    parts = []
    for city, df in frames.items():
        start = origin - pd.Timedelta(hours=ENCODER_H - 1)
        end = origin + pd.Timedelta(hours=DECODER_H)
        w = df[(df.timestamp >= start) & (df.timestamp <= end)].copy()
        w = w.sort_values("timestamp").reset_index(drop=True)
        need = [c for c in CORE_VARS if c not in ("wind_dir_sin", "wind_dir_cos")]
        w[need + FC_VARS] = w[need + FC_VARS].interpolate(limit=3, limit_direction="both")
        # hướng gió suy lại từ sin/cos sau nội suy để nhất quán
        for prefix in ("", "fc_"):
            ang = np.arctan2(w[f"{prefix}wind_dir_sin"], w[f"{prefix}wind_dir_cos"])
            w[f"{prefix}wind_direction_10m"] = (np.degrees(ang) + 360) % 360
        # decoder: biến unknown/target là placeholder (predict mode không dùng)
        future = w["timestamp"] > origin
        last_obs = w.loc[~future, CORE_VARS].iloc[-1]
        for col in CORE_VARS:
            w.loc[future, col] = last_obs[col]
        parts.append(add_calendar(w))
    return pd.concat(parts, ignore_index=True)


def load_model(dataset):
    """Dựng TFT từ checkpoint vòng 4, chạy CPU, không train lại.

    Checkpoint train trên GPU/Colab bằng pytorch-forecasting 1.8;
    load_from_checkpoint kéo theo metric CUDA nên dựng model mới cùng
    kiến trúc + loss mới rồi nạp state_dict (đã kiểm khớp 100%).
    """
    import torch
    from pytorch_forecasting import TemporalFusionTransformer
    from pytorch_forecasting.metrics import MultiLoss, QuantileLoss

    ckpt_path = CHECKPOINT if CHECKPOINT.exists() else FALLBACK_CHECKPOINT
    if not ckpt_path.exists():
        raise FileNotFoundError(f"Thiếu checkpoint TFT v4: {CHECKPOINT}")
    ck = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    hp = ck["hyper_parameters"]
    model = TemporalFusionTransformer.from_dataset(
        dataset,
        hidden_size=hp["hidden_size"],
        attention_head_size=hp["attention_head_size"],
        hidden_continuous_size=hp["hidden_continuous_size"],
        dropout=hp["dropout"], lstm_layers=hp["lstm_layers"],
        output_size=[3, 3, 3],
        loss=MultiLoss([QuantileLoss(quantiles=[0.1, 0.5, 0.9]) for _ in TARGETS]),
        log_interval=0, logging_metrics=[])
    state = {k: v.cpu() for k, v in ck["state_dict"].items()
             if not k.startswith(("loss.", "logging_metrics."))}
    missing, unexpected = model.load_state_dict(state, strict=False)
    if missing or unexpected:
        raise RuntimeError(f"state_dict không khớp: missing={missing} unexpected={unexpected}")
    model.eval()
    return model, ck


def run_inference(window, origin):
    import torch
    from pytorch_forecasting import TimeSeriesDataSet

    ckpt_path = CHECKPOINT if CHECKPOINT.exists() else FALLBACK_CHECKPOINT
    ck = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    dataset = TimeSeriesDataSet.from_parameters(
        ck["dataset_parameters"], window, predict=True, stop_randomization=True)
    if len(dataset) != len(CITIES):
        raise RuntimeError(f"Dataset inference có {len(dataset)} mẫu, cần {len(CITIES)}")
    model, _ = load_model(dataset)
    loader = dataset.to_dataloader(train=False, batch_size=len(CITIES), num_workers=0)
    raw = model.predict(loader, mode="raw", return_x=True)
    # thứ tự nhóm trong dataset_parameters: CanTho, DaNang, HaNoi, HaiPhong, HoChiMinh
    labels = ck["hyper_parameters"]["embedding_labels"]["city"]
    inv = {v: k for k, v in labels.items()}
    groups = [inv[int(g)] for g in raw.x["groups"].cpu().numpy().ravel()]
    preds = {}
    for i, city in enumerate(groups):
        preds[city] = {}
        for ti, target in enumerate(TARGETS):
            arr = np.sort(np.clip(raw.output.prediction[ti].cpu().numpy()[i], 0, None), axis=1)
            preds[city][target] = arr  # (72, 3) q10/q50/q90
    return preds


def build_payload(frames, window, origin, preds, filled):
    now_utc = datetime.now(timezone.utc)
    cities, records = {}, []
    for city, (name, _lat, _lon) in CITIES.items():
        enc = window[(window.city == city) & (window.timestamp <= origin)] \
            .sort_values("timestamp").copy()
        enc_aqi = add_vn_aqi(enc.assign(city=city))
        last = enc_aqi.iloc[-1]
        history = enc_aqi[["timestamp", "pm2_5", "pm10", "ozone", "vn_aqi"]].copy()
        history["timestamp"] = history["timestamp"].dt.strftime("%Y-%m-%dT%H:%M")
        # VN_AQI dự báo theo từng quantile, NowCast nối quan trắc + dự báo
        aqi_q, dominant = {}, None
        for qi, q in enumerate(["q10", "q50", "q90"]):
            pred_q = {t: preds[city][t][:, qi] for t in TARGETS}
            hist_pm = {"pm2_5": enc["pm2_5"].to_numpy()[-11:],
                       "pm10": enc["pm10"].to_numpy()[-11:]}
            aqi_q[q], dom = forecast_vn_aqi(pred_q, hist_pm)
            if q == "q50":
                dominant = dom
        levels = aqi_level(aqi_q["q50"]).astype(str)
        forecast = []
        for step in range(DECODER_H):
            ts = origin + pd.Timedelta(hours=step + 1)
            rec = {"city": city, "city_name": name,
                   "timestamp": ts.strftime("%Y-%m-%dT%H:%M"),
                   "horizon_h": step + 1,
                   "vn_aqi_q10": int(aqi_q["q10"][step]),
                   "vn_aqi_q50": int(aqi_q["q50"][step]),
                   "vn_aqi_q90": int(aqi_q["q90"][step]),
                   "vn_aqi_level": levels[step],
                   "dominant_pollutant": str(dominant[step])}
            for target in TARGETS:
                for qi, q in enumerate(["q10", "q50", "q90"]):
                    rec[f"{target}_{q}"] = round(float(preds[city][target][step, qi]), 2)
            forecast.append(rec)
            records.append(rec)
        cities[city] = {
            "name": name,
            "updated_at": origin.strftime("%Y-%m-%d %H:%M:%S"),
            "current": {
                "pm2_5": round(float(last["pm2_5"]), 1),
                "pm10": round(float(last["pm10"]), 1),
                "ozone": round(float(last["ozone"]), 1),
                "vn_aqi": int(last["vn_aqi"]),
                "level": str(last["vn_aqi_level"]),
                "dominant": str(last["dominant_pollutant"]),
                "temperature_2m": round(float(last["temperature_2m"]), 1),
                "relative_humidity_2m": round(float(last["relative_humidity_2m"]), 1),
                "wind_speed_10m": round(float(last["wind_speed_10m"]), 1),
                "precipitation": round(float(last["precipitation"]), 2),
                "nitrogen_dioxide": round(float(last["nitrogen_dioxide"]), 1),
                "carbon_monoxide": round(float(last["carbon_monoxide"]), 1),
                "shortwave_radiation": round(float(last["shortwave_radiation"]), 1),
                "cloud_cover": round(float(last["cloud_cover"]), 1),
            },
            "history": history.round(1).to_dict("records"),
            "forecast": forecast,
        }
    payload = {
        "schema_version": 1,
        "generated_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generated_at_vn": now_utc.astimezone(TZ).strftime("%Y-%m-%d %H:%M:%S"),
        "data_origin": origin.strftime("%Y-%m-%d %H:%M:%S"),
        "timezone": "Asia/Ho_Chi_Minh",
        "model": {
            "name": "Temporal Fusion Transformer (TFT v4)",
            "checkpoint": "tft-v4-epoch=00-val_loss=27.3993.ckpt",
            "encoder_hours": ENCODER_H, "decoder_hours": DECODER_H,
            "targets": TARGETS, "quantiles": [0.1, 0.5, 0.9],
            "known_future": "calendar + fc_* previous_day3",
            "note": "PM2.5/PM10/O3 dự báo là đầu ra TFT; VN_AQI dự báo tính "
                    "từ 3 chất này (cận dưới). Số hiện tại là dữ liệu đầu vào "
                    "Open-Meteo/CAMS tại mốc dữ liệu, không phải dự báo TFT.",
        },
        "source": "Open-Meteo Air Quality API (CAMS) + Weather Forecast API "
                  "+ Previous Runs API (previous_day3)",
        "interpolated_cells": filled,
        "cities": cities,
    }
    return payload, records


def validate(payload, records):
    assert set(payload["cities"]) == set(CITIES), "thiếu thành phố"
    assert len(records) == len(CITIES) * DECODER_H, f"{len(records)} records"
    origin = pd.Timestamp(payload["data_origin"])
    for city, data in payload["cities"].items():
        fc = data["forecast"]
        assert len(fc) == DECODER_H, city
        assert len(data["history"]) == ENCODER_H, city
        stamps = pd.to_datetime([r["timestamp"] for r in fc])
        assert stamps[0] == origin + pd.Timedelta(hours=1), city
        assert (stamps.to_series().diff().dropna() == pd.Timedelta(hours=1)).all(), city
        for rec in fc:
            for target in TARGETS:
                vals = [rec[f"{target}_q10"], rec[f"{target}_q50"], rec[f"{target}_q90"]]
                assert all(np.isfinite(vals)) and vals == sorted(vals), (city, rec)
            assert np.isfinite([rec["vn_aqi_q10"], rec["vn_aqi_q50"], rec["vn_aqi_q90"]]).all()
    return True


def main():
    parser = argparse.ArgumentParser(description="Inference TFT v4 theo giờ")
    parser.add_argument("--out-dir", default=str(ROOT / "app"))
    parser.add_argument("--force", action="store_true",
                        help="ghi lại kể cả mốc dữ liệu không đổi")
    args = parser.parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    frames = {}
    for city, (_name, lat, lon) in CITIES.items():
        print(f"fetch {city}", flush=True)
        frames[city] = fetch_city(city, lat, lon)
    origin, filled = choose_origin(frames)
    print(f"data_origin={origin} interpolated={filled}", flush=True)

    json_path = out_dir / "forecast.json"
    if json_path.exists() and not args.force:
        try:
            old = json.loads(json_path.read_text(encoding="utf-8"))
            if old.get("data_origin") == origin.strftime("%Y-%m-%d %H:%M:%S"):
                print("Mốc dữ liệu không đổi, giữ nguyên forecast cũ "
                      "(tránh commit rác). Dùng --force để ghi lại.")
                return
        except Exception:
            pass

    window = build_window(frames, origin)
    preds = run_inference(window, origin)
    payload, records = build_payload(frames, window, origin, preds, filled)
    validate(payload, records)
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                         encoding="utf-8")
    pd.DataFrame(records).to_csv(out_dir / "forecast.csv", index=False)
    print(f"Saved {json_path} origin={payload['data_origin']} "
          f"generated={payload['generated_at_vn']} records={len(records)}")


if __name__ == "__main__":
    main()
