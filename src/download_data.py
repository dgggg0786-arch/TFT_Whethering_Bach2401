"""Tải dữ liệu vòng 4: 5 thành phố lớn, từ 2024-01-01, một nguồn Open-Meteo.

Quyết định người dùng 2026-12-24: "lấy từ 2024 đi" — cả 19 trường chính và biến
dự báo thời tiết previous_day3 cho decoder đều lấy từ 2024 để mọi mẫu đủ biến
và nhất quán. Validation/test giữ nguyên mốc cũ (2025-07-01 / 2026-01-01).

Ba endpoint của cùng nhà cung cấp Open-Meteo, cùng tọa độ, múi giờ Asia/Ho_Chi_Minh:
  1) Air Quality API (CAMS): 9 biến ô nhiễm/khí quyển.
  2) Historical Weather API (ERA5): 10 biến khí tượng quan trắc/tái phân tích.
  3) Previous Runs API: dự báo thời tiết phát hành 72 giờ trước giờ đích
     (hậu tố _previous_day3) cho 10 biến khí tượng -> cột fc_*.
     Tại mọi gốc dự báo, fc_* của toàn bộ decoder 72h đều đã biết trước
     (phát hành trước gốc dự báo), nên dùng làm known-future không leakage.
     Archive previous runs bắt đầu khoảng 2024-01 (thiếu những giờ đầu tháng
     1/2024); khoảng chung cuối cùng cắt tại mốc đầu tiên mọi thành phố đều
     đủ 19 trường chính + fc_*, ghi rõ trong báo cáo chất lượng.

Chạy:  python src/main.py download
Kết quả:
  data/air_quality_5cities_hourly.csv            (19 trường + fc_* + lịch + VN_AQI)
  data/weather_forecast_previous_day3_5cities.csv (riêng fc_* theo city+timestamp)
  data/data_quality_report_5cities.json
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import add_vn_aqi  # noqa: E402

START, END = "2024-01-01", "2026-12-24"   # người dùng: từ 2024 đến tháng 12/2026 muộn nhất đủ dữ liệu (gần đủ 4 năm); khoảng chung tự cắt tại mốc cuối mọi thành phố đủ 19 trường + fc_*
TIMEZONE = "Asia/Ho_Chi_Minh"
CITIES = {
    "HaNoi": (21.0285, 105.8542),
    "HoChiMinh": (10.8231, 106.6297),
    "DaNang": (16.0544, 108.2022),
    "HaiPhong": (20.8449, 106.6881),
    "CanTho": (10.0452, 105.7469),
}
POLLUTANTS = ["pm2_5", "pm10", "ozone", "nitrogen_dioxide", "sulphur_dioxide", "carbon_monoxide",
              "dust", "aerosol_optical_depth", "uv_index"]
WEATHER = ["temperature_2m", "relative_humidity_2m", "dew_point_2m", "surface_pressure",
           "cloud_cover", "wind_speed_10m", "wind_direction_10m", "wind_gusts_10m",
           "precipitation", "shortwave_radiation"]
CORE_VARS = POLLUTANTS + WEATHER          # 19 trường đo chính
FC_VARS = [f"fc_{v}" for v in WEATHER if v != "wind_direction_10m"] + ["fc_wind_dir_sin", "fc_wind_dir_cos"]
ROOT = Path(__file__).resolve().parent.parent


def fetch(base_url, lat, lon, variables, start, end, rename=None):
    params = {"latitude": lat, "longitude": lon, "hourly": ",".join(variables),
              "start_date": start, "end_date": end, "timezone": TIMEZONE}
    url = base_url + "?" + urllib.parse.urlencode(params)
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=180) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            break
        except Exception as exc:
            if attempt == 4:
                raise
            print(f"  retry {attempt + 1}: {exc}", flush=True)
            time.sleep(10 * (attempt + 1))
    if "hourly" not in payload:
        raise RuntimeError(f"API không trả hourly: {str(payload)[:500]}")
    hourly = payload["hourly"]
    df = pd.DataFrame({"timestamp": pd.to_datetime(hourly["time"])})
    for var in variables:
        out = (rename or {}).get(var, var)
        df[out] = pd.to_numeric(pd.Series(hourly.get(var, [None] * len(df))), errors="coerce")
    return df


def fetch_city(city, lat, lon):
    frames = []
    for year in range(int(START[:4]), int(END[:4]) + 1):
        start = max(START, f"{year}-01-01")
        end = min(END, f"{year}-12-31")
        print(f"{city} {start} -> {end}", flush=True)
        aq = fetch("https://air-quality-api.open-meteo.com/v1/air-quality",
                   lat, lon, POLLUTANTS, start, end)
        wx = fetch("https://archive-api.open-meteo.com/v1/archive",
                   lat, lon, WEATHER, start, end)
        fc_req = [f"{v}_previous_day3" for v in WEATHER]
        fc = fetch("https://previous-runs-api.open-meteo.com/v1/forecast",
                   lat, lon, fc_req, start, end,
                   rename={f"{v}_previous_day3": f"fc_{v}" for v in WEATHER})
        frames.append(aq.merge(wx, on="timestamp", how="outer")
                        .merge(fc, on="timestamp", how="outer"))
        time.sleep(2)
    df = pd.concat(frames, ignore_index=True).drop_duplicates("timestamp").sort_values("timestamp")
    full_index = pd.date_range(df["timestamp"].min(), df["timestamp"].max(), freq="h")
    df = df.set_index("timestamp").reindex(full_index).rename_axis("timestamp").reset_index()
    df["city"] = city
    df["latitude"], df["longitude"] = lat, lon
    # hướng gió dự báo -> sin/cos (biến vòng tròn)
    df["fc_wind_dir_sin"] = np.sin(np.deg2rad(df["fc_wind_direction_10m"]))
    df["fc_wind_dir_cos"] = np.cos(np.deg2rad(df["fc_wind_direction_10m"]))
    return df


def main():
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=5) as ex:
        frames = list(ex.map(lambda kv: fetch_city(kv[0], *kv[1]), CITIES.items()))
    raw = pd.concat(frames, ignore_index=True)
    report = {
        "source": "Open-Meteo (Air Quality API/CAMS + Historical Weather API/ERA5 + Previous Runs API)",
        "decision": "Người dùng chốt 2026-12-24: lấy dữ liệu từ 2024-01-01 đến tháng 12/2026 "
                    "muộn nhất mà cả 19 trường chính + fc_* previous_day3 đều đầy đủ cho "
                    "5 thành phố (gần đủ 4 năm); validation/test giữ nguyên mốc "
                    "2025-07-01 / 2026-01-01, đánh giá so sánh trên khoảng test cũ "
                    "đến 2026-12-09, phần mới nhất dùng cho forecast app.",
        "requested_range": [START, END], "timezone": TIMEZONE,
        "forecast_variables": {
            "api": "https://previous-runs-api.open-meteo.com/v1/forecast",
            "suffix": "_previous_day3",
            "meaning": "Dự báo phát hành 72 giờ trước giờ đích; tại mọi gốc dự báo, "
                       "fc_* của toàn bộ decoder 72h đều đã biết trước -> known-future, không leakage.",
            "columns": FC_VARS,
        },
        "cities": {},
    }
    for city, g in raw.groupby("city"):
        fc_first = g.dropna(subset=FC_VARS)["timestamp"].min()
        report["cities"][city] = {
            "coordinates": list(CITIES[city]),
            "rows": int(len(g)),
            "first_timestamp": str(g["timestamp"].min()),
            "last_timestamp": str(g["timestamp"].max()),
            "duplicate_timestamps": int(g["timestamp"].duplicated().sum()),
            "missing_pct_before_fill_core": {v: round(float(g[v].isna().mean() * 100), 4)
                                             for v in CORE_VARS},
            "missing_pct_before_fill_fc": {v: round(float(g[v].isna().mean() * 100), 4)
                                           for v in FC_VARS},
            "fc_first_complete_timestamp": str(fc_first) if pd.notna(fc_first) else None,
        }

    # Khoảng chung mọi thành phố đều đủ 19 trường chính + fc_*
    complete = raw.dropna(subset=CORE_VARS + FC_VARS)
    common_start = complete.groupby("city")["timestamp"].min().max()
    common_end = complete.groupby("city")["timestamp"].max().min()
    df = raw[(raw["timestamp"] >= common_start) & (raw["timestamp"] <= common_end)].copy()
    report["common_complete_range"] = [str(common_start), str(common_end)]
    report["note_common_start"] = (
        "Yêu cầu lấy từ 2024-01-01; archive previous runs thiếu những giờ đầu tháng "
        "1/2024 nên khoảng chung hiệu dụng bắt đầu tại mốc đầu tiên mọi thành phố "
        "đều đủ fc_* (xem fc_first_complete_timestamp từng thành phố).")

    # Nội suy giờ thiếu lẻ tẻ ở giữa chuỗi (nếu có), ghi số lượng
    filled_counts, parts = {}, []
    for city, g in df.groupby("city"):
        g = g.sort_values("timestamp").copy()
        before = g[CORE_VARS + FC_VARS].isna().sum()
        g[CORE_VARS + FC_VARS] = g.set_index("timestamp")[CORE_VARS + FC_VARS] \
            .interpolate(method="time", limit_direction="both").to_numpy()
        filled_counts[city] = {v: int(before[v]) for v in CORE_VARS + FC_VARS if before[v] > 0}
        parts.append(g)
    df = pd.concat(parts, ignore_index=True)
    report["interpolated_cells"] = filled_counts

    ts = df["timestamp"]
    df["hour"] = ts.dt.hour
    df["day_of_week"] = ts.dt.dayofweek
    df["month"] = ts.dt.month
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24)
    df["dow_sin"] = np.sin(2 * np.pi * df["day_of_week"] / 7)
    df["dow_cos"] = np.cos(2 * np.pi * df["day_of_week"] / 7)
    df["wind_dir_sin"] = np.sin(np.deg2rad(df["wind_direction_10m"]))
    df["wind_dir_cos"] = np.cos(np.deg2rad(df["wind_direction_10m"]))
    df["time_idx"] = df.groupby("city").cumcount()

    df = add_vn_aqi(df)
    df = df.dropna(subset=["nowcast_pm2_5", "nowcast_pm10"]).reset_index(drop=True)
    df["time_idx"] = df.groupby("city").cumcount()
    # fc_wind_direction_10m thô không đưa vào model (đã có sin/cos) nhưng giữ trong file fc riêng
    fc_file = df[["city", "timestamp", "time_idx"] + FC_VARS + ["fc_wind_direction_10m"]].copy()
    df = df.drop(columns=["fc_wind_direction_10m"])

    for city, g in df.groupby("city"):
        report["cities"][city].update({
            "final_rows": int(len(g)),
            "final_range": [str(g["timestamp"].min()), str(g["timestamp"].max())],
            "missing_pct_final_core_fc": {
                v: round(float(g[v].isna().mean() * 100), 4) for v in CORE_VARS + FC_VARS},
            "target_stats": {
                v: {"mean": round(float(g[v].mean()), 2), "median": round(float(g[v].median()), 2),
                    "p95": round(float(g[v].quantile(0.95)), 2), "max": round(float(g[v].max()), 2)}
                for v in ["pm2_5", "pm10", "ozone"]},
            "vn_aqi_level_pct": (g["vn_aqi_level"].value_counts(normalize=True) * 100).round(2).to_dict(),
            "dominant_pollutant_pct": (g["dominant_pollutant"].value_counts(normalize=True) * 100).round(2).to_dict(),
        })

    out_csv = ROOT / "data" / "air_quality_5cities_hourly.csv"
    fc_csv = ROOT / "data" / "weather_forecast_previous_day3_5cities.csv"
    df.to_csv(out_csv, index=False)
    fc_file.to_csv(fc_csv, index=False)
    (ROOT / "data" / "data_quality_report_5cities.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\nSaved {out_csv} shape={df.shape}\nSaved {fc_csv} shape={fc_file.shape}")


if __name__ == "__main__":
    main()
