"""Điểm vào chính của bài TFT dự báo chất lượng không khí.

Lệnh chính:
    python src/main.py download          # tải dữ liệu 5 thành phố + fc_* (Open-Meteo)
    python src/main.py app               # sinh app/index.html từ forecast TFT v4
    python src/main.py train tft-optuna  # Optuna tìm siêu tham số TFT
    python src/main.py train tft         # TFT final
    python src/main.py train lstm        # LSTM so sánh
    python src/main.py train itransformer
    python src/main.py train arima
    python src/main.py train baselines
    python src/main.py report            # báo cáo thống kê vòng 4

Mỗi thuật toán một file train riêng (train_tft.py, train_lstm.py,
train_arima.py, train_itransformer.py, baselines.py); helper dùng chung ở
common.py; tải dữ liệu ở download_data.py; báo cáo ở report.py.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, nowcast, sub_aqi  # noqa: E402

TARGETS = ["pm2_5", "pm10", "ozone"]
CITY_NAMES = {"HaNoi": "Hà Nội", "HoChiMinh": "TP.HCM", "DaNang": "Đà Nẵng",
              "HaiPhong": "Hải Phòng", "CanTho": "Cần Thơ"}


# ------------------------------------------------------------------ app demo
def demo_forecast(g: pd.DataFrame) -> pd.DataFrame:
    """Dự báo demo mùa vụ 7 ngày (chỉ khi chưa có forecast TFT thật)."""
    g = g.sort_values("timestamp").reset_index(drop=True)
    origin = g["timestamp"].iloc[-1]
    rows = []
    for h in range(1, 73):
        t = origin + pd.Timedelta(hours=h)
        row = {"timestamp": t, "horizon_h": h}
        for target in TARGETS:
            same_hour = g.loc[g["timestamp"].dt.hour == t.hour, target].tail(7)
            seasonal = float(same_hour.mean())
            recent_ratio = float(g[target].tail(24).mean() / max(g[target].tail(168).mean(), 1e-9))
            ratio = 1 + (np.clip(recent_ratio, 0.7, 1.4) - 1) * np.exp(-h / 36)
            pred = max(seasonal * ratio, 0.0)
            spread = 0.22 + 0.005 * h
            row[f"{target}_q10"] = round(pred * (1 - spread), 1)
            row[f"{target}_q50"] = round(pred, 1)
            row[f"{target}_q90"] = round(pred * (1 + spread), 1)
        rows.append(row)
    return pd.DataFrame(rows)


def add_forecast_aqi(g: pd.DataFrame, fc: pd.DataFrame) -> pd.DataFrame:
    """VN_AQI dự báo (cận dưới từ 3 chất): NowCast nối quan trắc + dự báo."""
    out = fc.copy()
    for q in ["q10", "q50", "q90"]:
        aqi = {}
        for target in ["pm2_5", "pm10"]:
            hist = pd.concat([g[target].tail(11).reset_index(drop=True),
                              out[f"{target}_{q}"].reset_index(drop=True)], ignore_index=True)
            aqi[target] = sub_aqi(nowcast(hist).iloc[11:].to_numpy(), target)
        aqi["ozone"] = sub_aqi(out[f"ozone_{q}"].to_numpy(), "ozone")
        mat = np.vstack([aqi[t] for t in TARGETS])
        out[f"vn_aqi_{q}"] = np.round(np.nanmax(mat, axis=0)).astype(int)
        if q == "q50":
            out["dominant_pollutant"] = [TARGETS[i] for i in np.nanargmax(mat, axis=0)]
    return out


DOMINANT_CODES = ["pm2_5", "pm10", "ozone", "nitrogen_dioxide",
                  "sulphur_dioxide", "carbon_monoxide"]


def build_history_daily(g: pd.DataFrame) -> dict:
    """Tóm tắt lịch sử theo ngày để chatbot tra quá khứ mọi trường dữ liệu.

    Mỗi hàng là một ngày liên tiếp từ ``start``; thứ tự cột cố định, khớp
    hằng HIST trong app/template.html:
    [giờ, AQI tb, AQI max, PM2.5, PM10, O3, NO2, SO2, CO, dust, AOD,
     UV max, nhiệt tb/min/max, ẩm, điểm sương, áp suất, mây, gió tb/max,
     hướng gió, giật max, mưa tổng, bức xạ tb, mã chất chính].
    Các chất/thời tiết là trung bình ngày trừ các cột ghi max/min/tổng.
    """
    g = g.copy()
    g["date"] = g["timestamp"].dt.normalize()
    daily = g.groupby("date").agg(
        hours=("timestamp", "size"), aqi_mean=("vn_aqi", "mean"),
        aqi_max=("vn_aqi", "max"), pm2_5=("pm2_5", "mean"),
        pm10=("pm10", "mean"), ozone=("ozone", "mean"),
        no2=("nitrogen_dioxide", "mean"), so2=("sulphur_dioxide", "mean"),
        co=("carbon_monoxide", "mean"), dust=("dust", "mean"),
        aod=("aerosol_optical_depth", "mean"), uv_max=("uv_index", "max"),
        temp_mean=("temperature_2m", "mean"), temp_min=("temperature_2m", "min"),
        temp_max=("temperature_2m", "max"),
        humidity=("relative_humidity_2m", "mean"),
        dew=("dew_point_2m", "mean"), pressure=("surface_pressure", "mean"),
        cloud=("cloud_cover", "mean"), wind_mean=("wind_speed_10m", "mean"),
        wind_max=("wind_speed_10m", "max"), gust_max=("wind_gusts_10m", "max"),
        rain=("precipitation", "sum"),
        radiation=("shortwave_radiation", "mean"),
        wind_sin=("wind_dir_sin", "mean"), wind_cos=("wind_dir_cos", "mean"),
    )
    daily["wind_dir"] = (np.degrees(np.arctan2(daily["wind_sin"],
                                               daily["wind_cos"])) + 360) % 360
    dominant = (g.groupby(["date", "dominant_pollutant"]).size()
                .unstack(fill_value=0).idxmax(axis=1))
    daily["dominant"] = dominant.map(
        {name: i for i, name in enumerate(DOMINANT_CODES)}).fillna(0).astype(int)
    cols = ["hours", "aqi_mean", "aqi_max", "pm2_5", "pm10", "ozone", "no2",
            "so2", "co", "dust", "aod", "uv_max", "temp_mean", "temp_min",
            "temp_max", "humidity", "dew", "pressure", "cloud", "wind_mean",
            "wind_max", "wind_dir", "gust_max", "rain", "radiation", "dominant"]
    rows = []
    for rec in daily[cols].itertuples(index=False):
        row = []
        for j, value in enumerate(rec):
            value = round(float(value), 3 if j == 10 else 1)
            row.append(int(value) if value == int(value) else value)
        rows.append(row)
    return {"start": daily.index.min().strftime("%Y-%m-%d"),
            "end": daily.index.max().strftime("%Y-%m-%d"), "rows": rows}


def build_app_data() -> dict:
    """Dữ liệu app: đủ 5 thành phố lớn, forecast TFT v4 (thắng validation mốc v1).

    TFT v4 validation MAE Hà Nội+TP.HCM 15,777 < mốc v1 17,700 nên thay
    forecast app theo quy tắc chọn bằng validation. Forecast tính từ mốc
    cuối dataset lịch sử 2026-12-24 23:00, không phải thời gian thực.
    """
    df = pd.read_csv(ROOT / "data" / "air_quality_5cities_hourly.csv",
                     parse_dates=["timestamp"])
    df = df[df.city.isin(CITY_NAMES)]
    tft_path = ROOT / "results" / "forecast_next_72h_v4.json"
    tft_raw = json.loads(tft_path.read_text(encoding="utf-8")) if tft_path.exists() else None
    tft = {}
    if isinstance(tft_raw, list):
        for rec in tft_raw:
            if rec["city"] in CITY_NAMES:
                tft.setdefault(rec["city"], []).append(rec)
    data = {"model_status": "TFT" if tft else "DEMO_BASELINE", "cities": {}}
    for city, g in df.groupby("city"):
        g = g.sort_values("timestamp")
        last = g.iloc[-1]
        if tft and city in tft:
            fc = pd.DataFrame(tft[city]).sort_values("timestamp").reset_index(drop=True)
            fc["timestamp"] = pd.to_datetime(fc["timestamp"])
            if "vn_aqi_q50" not in fc.columns:
                fc = add_forecast_aqi(g, fc)
        else:
            fc = add_forecast_aqi(g, demo_forecast(g))
        fc["timestamp"] = fc["timestamp"].dt.strftime("%Y-%m-%dT%H:%M")
        hist = g.tail(168)[["timestamp", "pm2_5", "pm10", "ozone", "vn_aqi"]].copy()
        hist["timestamp"] = hist["timestamp"].dt.strftime("%Y-%m-%dT%H:%M")
        data["cities"][city] = {
            "name": CITY_NAMES[city],
            "updated_at": str(last["timestamp"]),
            "current": {
                "pm2_5": float(last["pm2_5"]), "pm10": float(last["pm10"]),
                "ozone": float(last["ozone"]), "vn_aqi": int(last["vn_aqi"]),
                "level": str(last["vn_aqi_level"]),
                "dominant": str(last["dominant_pollutant"]),
                "temperature_2m": float(last["temperature_2m"]),
                "relative_humidity_2m": float(last["relative_humidity_2m"]),
                "wind_speed_10m": float(last["wind_speed_10m"]),
                "precipitation": float(last["precipitation"]),
                "nitrogen_dioxide": float(last["nitrogen_dioxide"]),
                "carbon_monoxide": float(last["carbon_monoxide"]),
                "shortwave_radiation": float(last["shortwave_radiation"]),
                "cloud_cover": float(last["cloud_cover"]),
            },
            "history": hist.round(1).to_dict("records"),
            "history_daily": build_history_daily(g),
            "forecast": fc.round(1).to_dict("records"),
        }
    return data


def build_app() -> None:
    data = build_app_data()
    template = (ROOT / "app" / "template.html").read_text(encoding="utf-8")
    html = template.replace("__APP_DATA__", json.dumps(data, ensure_ascii=False))
    out = ROOT / "app" / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"Saved {out} ({out.stat().st_size/1024:.0f} KB), model_status={data['model_status']}")


# ------------------------------------------------------------------ CLI
def main() -> None:
    parser = argparse.ArgumentParser(description="TFT dự báo chất lượng không khí — điểm vào chính")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("download", help="tải dữ liệu 5 thành phố + fc_* từ Open-Meteo")
    sub.add_parser("app", help="sinh app/index.html từ forecast TFT v4")
    sub.add_parser("report", help="báo cáo thống kê vòng 4")
    p_train = sub.add_parser("train", help="train từng thuật toán")
    p_train.add_argument("model", choices=["tft-optuna", "tft", "lstm",
                                           "itransformer", "arima", "baselines"])
    p_train.add_argument("--trials", type=int, default=8, help="số trial Optuna")
    args = parser.parse_args()

    if args.cmd == "download":
        import download_data
        download_data.main()
    elif args.cmd == "app":
        build_app()
    elif args.cmd == "report":
        import report
        report.stage_report()
    elif args.model == "tft-optuna":
        import train_tft
        train_tft.stage_optuna(args.trials)
    elif args.model == "tft":
        import train_tft
        train_tft.stage_final()
    elif args.model == "lstm":
        import train_lstm
        train_lstm.stage_lstm()
    elif args.model == "itransformer":
        import train_itransformer
        train_itransformer.stage_itransformer()
    elif args.model == "arima":
        import train_arima
        train_arima.stage_arima()
    elif args.model == "baselines":
        import baselines
        baselines.stage_baselines()


if __name__ == "__main__":
    main()
