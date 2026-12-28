# Thống kê vòng 4 — 5 thành phố lớn + dự báo thời tiết vào decoder

Người dùng chốt: đưa dự báo thời tiết tương lai vào decoder, thêm đủ 5 thành phố lớn (Hà Nội, TP.HCM, Đà Nẵng, Hải Phòng, Cần Thơ), dữ liệu lấy từ 2024-01-01. Khoảng chung hiệu dụng 2024-01-21 20:00:00 đến 2026-12-24 23:00:00 (archive previous runs thiếu giờ đầu tháng 1/2024). Nguồn duy nhất Open-Meteo; known-future = lịch + fc_* previous_day3 (phát hành 72h trước giờ đích, không leakage); quan trắc tương lai thật không vào decoder. Split giữ nguyên: train ≤2025-06-30, validation 2025-07-01..2025-12-31, test từ 2026-01-01; encoder 168h, decoder 72h, gốc cách 6 giờ; test so sánh giữ khoảng cũ đến 2026-12-09 dù dữ liệu kéo dài tới tháng 12/2026 muộn nhất đủ dữ liệu (phần mới nhất dùng cho forecast app); chọn model bằng validation Hà Nội+TP.HCM. Lưu ý train vòng 4 ngắn hơn vòng 1-3 (từ 2024 thay vì 2023) nên so sánh validation/test cùng mốc nhưng lượng dữ liệu train khác nhau.

## Cấu hình tft_v4
```json
{
  "model": "tft_v4",
  "hp": {
    "hidden_size": 16,
    "attention_head_size": 2,
    "hidden_continuous_size": 32,
    "dropout": 0.26401749605425895,
    "learning_rate": 0.001829351732859454,
    "weight_decay": 6.290644294586145e-06,
    "lstm_layers": 1
  },
  "optuna_best_val_loss_trial": 25.556724548339844,
  "n_params": 146392,
  "train_seconds": 1845.8403079509735,
  "best_val_loss": 27.399255752563477,
  "best_epoch": 0,
  "val_losses": [
    27.399255752563477,
    31.58365821838379,
    28.53776741027832,
    30.906471252441406
  ],
  "epochs_run": 4,
  "checkpoint": "/content/tft-air-quality/results/checkpoints_v4/tft-v4-epoch=00-val_loss=27.3993.ckpt",
  "data": {
    "data_start": "2024-01-21 20:00:00",
    "data_end": "2026-12-24 23:00:00",
    "rows_per_city": 25636,
    "cities": [
      "HaNoi",
      "HoChiMinh",
      "DaNang",
      "HaiPhong",
      "CanTho"
    ],
    "decision": "Dữ liệu từ 2024-01-01 theo quyết định người dùng; khoảng chung hiệu dụng bắt đầu khi fc_* (previous_day3) đầy đủ mọi thành phố.",
    "train_end_pos": 12627,
    "val_end_pos": 17043,
    "known_future": "calendar + fc_* previous_day3 (phát hành 72h trước giờ đích)"
  },
  "fc_future_source": {
    "CanTho": "previous_day3_api",
    "DaNang": "previous_day3_api",
    "HaNoi": "previous_day3_api",
    "HaiPhong": "previous_day3_api",
    "HoChiMinh": "previous_day3_api"
  },
  "validation_mae_main_cities": 15.777047157287598,
  "validation_mae_all_cities": 14.518406867980957,
  "config": {
    "max_epochs": 15,
    "limit_train_batches": "full",
    "limit_val_batches": "full",
    "batch_size": 64,
    "early_stopping": "patience_3",
    "seed": 42,
    "known_future": "calendar + fc_* previous_day3"
  },
  "importance_note": "attention shape=(168,); top encoder positions: [167, 166, 165, 164, 144, 145, 143, 163, 146, 162]"
}
```

## Cấu hình lstm_v4
```json
{
  "model": "lstm_v4",
  "config": {
    "hidden": 128,
    "layers": 2,
    "dropout": 0.15,
    "lr": 0.001,
    "weight_decay": 0.0001,
    "batch_size": 64,
    "max_epochs": 30,
    "patience": 5,
    "train_stride": 6,
    "seeds": [
      42,
      123,
      2026
    ],
    "cities": [
      "HaNoi",
      "HoChiMinh",
      "DaNang",
      "HaiPhong",
      "CanTho"
    ],
    "loss": "L1(log1p standardized) + mean(|pred-a|/(a+10)) thang gốc",
    "note": "encoder 168h + fc_* previous_day3 của 72h tương lai theo từng mốc, 3-seed ensemble, early stopping validation"
  },
  "per_seed": [
    {
      "seed": 42,
      "best_epoch": 2,
      "best_val_loss": 0.8214169209174689,
      "epochs_run": 8,
      "checkpoint": "/content/tft-air-quality/results/checkpoint_lstm_v4_seed42.pt"
    },
    {
      "seed": 123,
      "best_epoch": 1,
      "best_val_loss": 0.8320170877388169,
      "epochs_run": 7,
      "checkpoint": "/content/tft-air-quality/results/checkpoint_lstm_v4_seed123.pt"
    },
    {
      "seed": 2026,
      "best_epoch": 3,
      "best_val_loss": 0.8083747183420381,
      "epochs_run": 9,
      "checkpoint": "/content/tft-air-quality/results/checkpoint_lstm_v4_seed2026.pt"
    }
  ],
  "train_seconds": 40.423933267593384,
  "data": {
    "data_start": "2024-01-21 20:00:00",
    "data_end": "2026-12-24 23:00:00",
    "rows_per_city": 25636,
    "cities": [
      "HaNoi",
      "HoChiMinh",
      "DaNang",
      "HaiPhong",
      "CanTho"
    ],
    "decision": "Dữ liệu từ 2024-01-01 theo quyết định người dùng; khoảng chung hiệu dụng bắt đầu khi fc_* (previous_day3) đầy đủ mọi thành phố.",
    "train_end_pos": 12627,
    "val_end_pos": 17043,
    "known_future": "calendar + fc_* previous_day3 (phát hành 72h trước giờ đích)"
  },
  "validation_mae_main_cities": 15.610815324953242,
  "validation_mae_all_cities": 13.771867963934477,
  "train_windows": 10325,
  "val_windows_earlystop": 905,
  "features": [
    "pm2_5",
    "pm10",
    "ozone",
    "nitrogen_dioxide",
    "sulphur_dioxide",
    "carbon_monoxide",
    "dust",
    "aerosol_optical_depth",
    "uv_index",
    "temperature_2m",
    "relative_humidity_2m",
    "dew_point_2m",
    "surface_pressure",
    "cloud_cover",
    "wind_speed_10m",
    "wind_dir_sin",
    "wind_dir_cos",
    "wind_gusts_10m",
    "precipitation",
    "shortwave_radiation",
    "hour_sin",
    "hour_cos",
    "dow_sin",
    "dow_cos",
    "is_weekend",
    "city_onehot_5"
  ],
  "fc_features": [
    "fc_temperature_2m",
    "fc_relative_humidity_2m",
    "fc_dew_point_2m",
    "fc_surface_pressure",
    "fc_cloud_cover",
    "fc_wind_speed_10m",
    "fc_wind_dir_sin",
    "fc_wind_dir_cos",
    "fc_wind_gusts_10m",
    "fc_precipitation",
    "fc_shortwave_radiation"
  ]
}
```

## Optuna vòng 4 (TFT)
8 trial, max 8 epoch, early stopping patience 3, 200 train batch ×64, full validation 5 thành phố.
| trial | hidden_size | attention_head_size | hidden_continuous_size | dropout | learning_rate | weight_decay | lstm_layers | best_val_loss | best_epoch | epochs_run | val_losses | n_params | seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 32 | 2 | 16 | 0.165 | 0.00220 | 2.54e-04 | 1 | 29.1313 | 0 | 4 | [29.1313, 29.7675, 34.7018, 30.8462] | 208265 | 651 |
| 1 | 16 | 2 | 16 | 0.196 | 0.00060 | 1.26e-04 | 1 | 26.9788 | 1 | 5 | [28.1594, 26.9788, 28.4386, 31.0579, 29.5983] | 109352 | 418 |
| 2 | 16 | 2 | 32 | 0.264 | 0.00183 | 6.29e-06 | 1 | 25.5567 | 3 | 7 | [27.6644, 27.7962, 27.4923, 25.5567, 27.9481, 26.707, 28.0937] | 146392 | 1062 |
| 3 | 32 | 4 | 16 | 0.387 | 0.00277 | 1.71e-03 | 1 | 30.0658 | 7 | 8 | [34.1563, 32.2472, 35.1547, 30.5447, 30.0855, 30.2869, 30.0736, 30.0658] | 207745 | 1300 |
| 4 | 16 | 2 | 32 | 0.159 | 0.00243 | 1.08e-05 | 1 | 26.7802 | 3 | 7 | [27.8419, 27.7769, 28.9515, 26.7802, 31.5326, 28.0526, 29.5865] | 146392 | 1060 |
| 5 | 16 | 4 | 32 | 0.344 | 0.00261 | 3.80e-03 | 1 | 30.0318 | 1 | 5 | [30.6169, 30.0318, 31.1764, 31.3987, 31.1121] | 146260 | 756 |
| 6 | 32 | 4 | 32 | 0.247 | 0.00056 | 2.07e-03 | 1 | 30.7527 | 0 | 4 | [30.7527, 31.4467, 33.3372, 32.6836] | 398433 | 351 |
| 7 | 16 | 2 | 16 | 0.397 | 0.00178 | 6.24e-06 | 1 | 27.4144 | 0 | 4 | [27.4144, 28.1587, 31.587, 28.0854] | 109352 | 328 |

## Xếp hạng chính — Hà Nội + TP.HCM (so vòng trước)

### Validation (căn cứ chọn model)
| model | MAE_mean | RMSE_mean | MAPE_mean | sMAPE_mean |
|---|---|---|---|---|
| lstm_v4 | 15.61 | 22.28 | 62.53 | 38.14 |
| tft_v4 | 15.78 | 20.95 | 73.94 | 37.80 |
| lstm | 16.94 | 23.62 | 69.08 | 41.00 |
| lstm_v3 | 17.07 | 23.78 | 70.84 | 41.52 |
| tft_v1 | 17.70 | 24.49 | 71.76 | 45.16 |
| tft_v2 | 17.71 | 24.48 | 73.60 | 42.39 |
| tft_v3 | 18.06 | 24.67 | 81.71 | 42.80 |
| itransformer | 18.50 | 27.02 | 68.40 | 43.01 |
| persistence | 19.52 | 27.75 | 70.98 | 46.76 |
| seasonal_naive_weekly | 21.63 | 30.41 | 79.98 | 50.62 |
| ensemble_v3 | 22.13 | 30.88 | 86.83 | 44.45 |
| arima | 26.37 | 32.80 | 262.95 | 61.01 |

### Test
| model | MAE_mean | RMSE_mean | MAPE_mean | sMAPE_mean |
|---|---|---|---|---|
| tft_v4 | 14.28 | 19.70 | 53.18 | 32.94 |
| lstm_v4 | 15.69 | 22.77 | 55.11 | 35.45 |
| tft_v3 | 15.82 | 22.59 | 60.28 | 36.24 |
| lstm_v3 | 16.43 | 23.36 | 59.34 | 37.25 |
| tft_v2 | 16.49 | 22.79 | 65.58 | 37.69 |
| lstm | 16.88 | 23.91 | 60.09 | 38.10 |
| tft_v1 | 17.27 | 24.49 | 62.67 | 39.37 |
| persistence | 17.92 | 25.37 | 61.32 | 41.51 |
| itransformer | 18.62 | 29.41 | 60.63 | 38.71 |
| ensemble_v3 | 20.37 | 29.28 | 64.74 | 38.48 |
| seasonal_naive_weekly | 21.86 | 30.76 | 75.38 | 47.92 |
| arima | 24.51 | 31.13 | 196.41 | 52.80 |

## Xếp hạng vòng 4 — đủ 5 thành phố

### Validation
| model | MAE_mean | RMSE_mean | MAPE_mean | sMAPE_mean |
|---|---|---|---|---|
| lstm_v4 | 13.77 | 19.70 | 49.38 | 35.42 |
| tft_v4 | 14.52 | 19.20 | 61.25 | 37.23 |

### Test
| model | MAE_mean | RMSE_mean | MAPE_mean | sMAPE_mean |
|---|---|---|---|---|
| tft_v4 | 13.35 | 18.51 | 45.94 | 32.45 |
| lstm_v4 | 13.80 | 20.15 | 44.77 | 32.92 |

## Metric test vòng 4 chi tiết (5 thành phố)
| model | city | target | horizon_h | n | MAE | RMSE | MAPE_pct | sMAPE_pct | bias |
|---|---|---|---|---|---|---|---|---|---|
| lstm_v4 | CanTho | ozone | 24 | 1361 | 14.81 | 21.60 | 33.99 | 26.80 | -9.06 |
| tft_v4 | CanTho | ozone | 24 | 1361 | 12.50 | 16.42 | 29.95 | 26.54 | -0.84 |
| lstm_v4 | CanTho | ozone | 48 | 1361 | 15.14 | 22.16 | 36.07 | 27.44 | -8.94 |
| tft_v4 | CanTho | ozone | 48 | 1361 | 12.81 | 16.83 | 30.27 | 26.71 | -0.40 |
| lstm_v4 | CanTho | ozone | 72 | 1361 | 15.34 | 22.64 | 38.01 | 27.98 | -8.83 |
| tft_v4 | CanTho | ozone | 72 | 1361 | 13.00 | 17.12 | 30.72 | 26.83 | -0.08 |
| lstm_v4 | CanTho | pm10 | 24 | 1361 | 8.52 | 14.86 | 28.87 | 27.30 | -3.10 |
| tft_v4 | CanTho | pm10 | 24 | 1361 | 11.26 | 16.82 | 42.04 | 33.86 | 4.16 |
| lstm_v4 | CanTho | pm10 | 48 | 1361 | 9.20 | 15.81 | 31.32 | 29.42 | -3.22 |
| tft_v4 | CanTho | pm10 | 48 | 1361 | 11.32 | 16.83 | 42.69 | 34.32 | 4.05 |
| lstm_v4 | CanTho | pm10 | 72 | 1361 | 9.63 | 16.40 | 32.97 | 30.68 | -3.24 |
| tft_v4 | CanTho | pm10 | 72 | 1361 | 11.34 | 16.86 | 43.10 | 34.44 | 4.09 |
| lstm_v4 | CanTho | pm2_5 | 24 | 1361 | 8.40 | 15.05 | 29.34 | 29.67 | -4.07 |
| tft_v4 | CanTho | pm2_5 | 24 | 1361 | 11.68 | 17.35 | 49.96 | 35.79 | 7.30 |
| lstm_v4 | CanTho | pm2_5 | 48 | 1361 | 9.05 | 15.97 | 31.81 | 31.91 | -4.19 |
| tft_v4 | CanTho | pm2_5 | 48 | 1361 | 11.71 | 17.35 | 50.60 | 36.12 | 7.21 |
| lstm_v4 | CanTho | pm2_5 | 72 | 1361 | 9.48 | 16.54 | 33.39 | 33.27 | -4.22 |
| tft_v4 | CanTho | pm2_5 | 72 | 1361 | 11.79 | 17.40 | 51.33 | 36.45 | 7.26 |
| lstm_v4 | DaNang | ozone | 24 | 1361 | 24.12 | 34.06 | 27.89 | 23.14 | 1.26 |
| tft_v4 | DaNang | ozone | 24 | 1360 | 26.40 | 36.76 | 29.27 | 24.04 | 7.67 |
| lstm_v4 | DaNang | ozone | 48 | 1361 | 26.44 | 36.83 | 30.28 | 25.19 | 1.26 |
| tft_v4 | DaNang | ozone | 48 | 1360 | 27.21 | 37.95 | 30.09 | 24.59 | 8.03 |
| lstm_v4 | DaNang | ozone | 72 | 1361 | 27.75 | 38.48 | 31.86 | 26.38 | 1.31 |
| tft_v4 | DaNang | ozone | 72 | 1360 | 27.58 | 38.56 | 30.66 | 24.90 | 8.51 |
| lstm_v4 | DaNang | pm10 | 24 | 1361 | 6.85 | 9.09 | 45.85 | 33.24 | 1.92 |
| tft_v4 | DaNang | pm10 | 24 | 1360 | 7.05 | 9.54 | 48.36 | 34.53 | 0.32 |
| lstm_v4 | DaNang | pm10 | 48 | 1361 | 7.36 | 9.77 | 48.67 | 35.19 | 1.89 |
| tft_v4 | DaNang | pm10 | 48 | 1360 | 7.11 | 9.63 | 48.91 | 34.78 | 0.34 |
| lstm_v4 | DaNang | pm10 | 72 | 1361 | 7.53 | 10.02 | 49.85 | 35.96 | 1.88 |
| tft_v4 | DaNang | pm10 | 72 | 1360 | 7.12 | 9.63 | 49.24 | 34.81 | 0.43 |
| lstm_v4 | DaNang | pm2_5 | 24 | 1361 | 5.92 | 8.38 | 44.47 | 34.34 | 0.21 |
| tft_v4 | DaNang | pm2_5 | 24 | 1360 | 6.54 | 9.07 | 54.33 | 37.87 | 0.40 |
| lstm_v4 | DaNang | pm2_5 | 48 | 1361 | 6.35 | 9.00 | 47.75 | 36.53 | 0.17 |
| tft_v4 | DaNang | pm2_5 | 48 | 1360 | 6.60 | 9.18 | 54.96 | 38.14 | 0.38 |
| lstm_v4 | DaNang | pm2_5 | 72 | 1361 | 6.62 | 9.28 | 49.83 | 38.09 | 0.15 |
| tft_v4 | DaNang | pm2_5 | 72 | 1360 | 6.62 | 9.19 | 55.37 | 38.26 | 0.45 |
| lstm_v4 | HaNoi | ozone | 24 | 1361 | 24.97 | 35.13 | 90.33 | 38.54 | -9.34 |
| tft_v4 | HaNoi | ozone | 24 | 1360 | 21.72 | 28.24 | 95.79 | 34.27 | 3.52 |
| lstm_v4 | HaNoi | ozone | 48 | 1361 | 25.58 | 35.93 | 93.11 | 39.17 | -9.28 |
| tft_v4 | HaNoi | ozone | 48 | 1360 | 22.02 | 28.59 | 98.44 | 34.41 | 3.91 |
| lstm_v4 | HaNoi | ozone | 72 | 1361 | 25.89 | 36.38 | 94.25 | 39.76 | -9.24 |
| tft_v4 | HaNoi | ozone | 72 | 1360 | 22.09 | 28.73 | 99.77 | 34.36 | 4.20 |
| lstm_v4 | HaNoi | pm10 | 24 | 1361 | 15.68 | 22.22 | 42.02 | 33.48 | 0.64 |
| tft_v4 | HaNoi | pm10 | 24 | 1360 | 15.49 | 22.10 | 39.84 | 33.44 | -2.66 |
| lstm_v4 | HaNoi | pm10 | 48 | 1361 | 16.55 | 23.40 | 44.30 | 35.03 | 0.47 |
| tft_v4 | HaNoi | pm10 | 48 | 1360 | 15.69 | 22.41 | 40.27 | 33.83 | -2.93 |
| lstm_v4 | HaNoi | pm10 | 72 | 1361 | 17.00 | 24.03 | 45.50 | 35.91 | 0.34 |
| tft_v4 | HaNoi | pm10 | 72 | 1360 | 15.87 | 22.70 | 40.72 | 34.20 | -3.00 |
| lstm_v4 | HaNoi | pm2_5 | 24 | 1361 | 14.79 | 22.60 | 36.59 | 32.16 | -4.18 |
| tft_v4 | HaNoi | pm2_5 | 24 | 1360 | 15.29 | 21.86 | 40.66 | 34.13 | -3.17 |
| lstm_v4 | HaNoi | pm2_5 | 48 | 1361 | 15.59 | 23.56 | 38.54 | 33.78 | -4.33 |
| tft_v4 | HaNoi | pm2_5 | 48 | 1360 | 15.46 | 22.18 | 40.96 | 34.44 | -3.43 |
| lstm_v4 | HaNoi | pm2_5 | 72 | 1361 | 16.17 | 24.21 | 40.05 | 35.07 | -4.43 |
| tft_v4 | HaNoi | pm2_5 | 72 | 1360 | 15.61 | 22.49 | 41.36 | 34.79 | -3.50 |
| lstm_v4 | HaiPhong | ozone | 24 | 1361 | 19.48 | 26.71 | 30.05 | 24.76 | -3.44 |
| tft_v4 | HaiPhong | ozone | 24 | 1360 | 18.70 | 24.78 | 28.95 | 23.22 | 4.68 |
| lstm_v4 | HaiPhong | ozone | 48 | 1361 | 20.91 | 28.49 | 32.07 | 26.49 | -3.39 |
| tft_v4 | HaiPhong | ozone | 48 | 1360 | 19.18 | 25.39 | 29.70 | 23.74 | 4.80 |
| lstm_v4 | HaiPhong | ozone | 72 | 1361 | 21.20 | 29.14 | 32.22 | 26.73 | -3.45 |
| tft_v4 | HaiPhong | ozone | 72 | 1360 | 19.37 | 25.67 | 30.03 | 23.91 | 4.98 |
| lstm_v4 | HaiPhong | pm10 | 24 | 1361 | 9.62 | 13.87 | 42.30 | 33.58 | 1.44 |
| tft_v4 | HaiPhong | pm10 | 24 | 1360 | 9.42 | 13.14 | 39.92 | 34.36 | -2.16 |
| lstm_v4 | HaiPhong | pm10 | 48 | 1361 | 10.33 | 14.63 | 45.50 | 36.02 | 1.40 |
| tft_v4 | HaiPhong | pm10 | 48 | 1360 | 9.59 | 13.41 | 40.62 | 34.90 | -2.19 |
| lstm_v4 | HaiPhong | pm10 | 72 | 1361 | 10.60 | 15.00 | 46.50 | 36.83 | 1.30 |
| tft_v4 | HaiPhong | pm10 | 72 | 1360 | 9.68 | 13.55 | 40.95 | 35.18 | -2.18 |
| lstm_v4 | HaiPhong | pm2_5 | 24 | 1361 | 8.84 | 13.80 | 38.34 | 33.65 | -1.72 |
| tft_v4 | HaiPhong | pm2_5 | 24 | 1360 | 9.23 | 13.08 | 42.15 | 35.91 | -2.02 |
| lstm_v4 | HaiPhong | pm2_5 | 48 | 1361 | 9.43 | 14.43 | 41.24 | 35.97 | -1.73 |
| tft_v4 | HaiPhong | pm2_5 | 48 | 1360 | 9.34 | 13.30 | 42.72 | 36.35 | -2.04 |
| lstm_v4 | HaiPhong | pm2_5 | 72 | 1361 | 9.64 | 14.76 | 42.24 | 36.78 | -1.80 |
| tft_v4 | HaiPhong | pm2_5 | 72 | 1360 | 9.44 | 13.43 | 43.17 | 36.70 | -2.01 |
| lstm_v4 | HoChiMinh | ozone | 24 | 1361 | 19.47 | 28.30 | 91.38 | 48.46 | -11.71 |
| tft_v4 | HoChiMinh | ozone | 24 | 1360 | 14.52 | 20.06 | 73.00 | 37.15 | -2.06 |
| lstm_v4 | HoChiMinh | ozone | 48 | 1361 | 20.07 | 28.93 | 95.97 | 49.74 | -11.65 |
| tft_v4 | HoChiMinh | ozone | 48 | 1360 | 14.64 | 20.22 | 74.54 | 37.38 | -1.71 |
| lstm_v4 | HoChiMinh | ozone | 72 | 1361 | 20.05 | 29.07 | 94.50 | 49.90 | -11.64 |
| tft_v4 | HoChiMinh | ozone | 72 | 1360 | 14.68 | 20.18 | 76.10 | 37.52 | -1.38 |
| lstm_v4 | HoChiMinh | pm10 | 24 | 1361 | 8.28 | 12.30 | 30.13 | 26.20 | 0.21 |
| tft_v4 | HoChiMinh | pm10 | 24 | 1360 | 9.25 | 12.71 | 32.52 | 28.27 | 0.94 |
| lstm_v4 | HoChiMinh | pm10 | 48 | 1361 | 8.81 | 12.85 | 32.30 | 27.91 | 0.18 |
| tft_v4 | HoChiMinh | pm10 | 48 | 1360 | 9.40 | 12.88 | 33.18 | 28.83 | 0.81 |
| lstm_v4 | HoChiMinh | pm10 | 72 | 1361 | 9.13 | 13.11 | 33.58 | 28.86 | 0.19 |
| tft_v4 | HoChiMinh | pm10 | 72 | 1360 | 9.46 | 12.94 | 33.49 | 29.06 | 0.79 |
| lstm_v4 | HoChiMinh | pm2_5 | 24 | 1361 | 7.78 | 12.24 | 28.28 | 26.74 | -2.36 |
| tft_v4 | HoChiMinh | pm2_5 | 24 | 1360 | 8.52 | 11.99 | 31.68 | 28.53 | -0.32 |
| lstm_v4 | HoChiMinh | pm2_5 | 48 | 1361 | 8.22 | 12.72 | 30.07 | 28.28 | -2.39 |
| tft_v4 | HoChiMinh | pm2_5 | 48 | 1360 | 8.67 | 12.16 | 32.31 | 29.08 | -0.42 |
| lstm_v4 | HoChiMinh | pm2_5 | 72 | 1361 | 8.47 | 12.92 | 31.15 | 29.13 | -2.38 |
| tft_v4 | HoChiMinh | pm2_5 | 72 | 1360 | 8.73 | 12.22 | 32.62 | 29.31 | -0.42 |

## VN_AQI test vòng 4
| model | city | n | level_accuracy_pct | aqi_mae | aqi_bias | alert101_precision_pct | alert101_recall_pct | alert151_precision_pct | alert151_recall_pct |
|---|---|---|---|---|---|---|---|---|---|
| tft_v4 | ALL_MAIN | 8160 | 59.34 | 20.19 | -2.86 | 68.62 | 52.51 | 72.67 | 22.64 |
| tft_v4 | ALL | 20403 | 63.77 | 18.66 | 1.45 | 56.68 | 52.18 | 47.70 | 27.71 |
| lstm_v4 | ALL_MAIN | 8166 | 61.25 | 19.59 | -5.48 | 77.60 | 39.27 | 81.25 | 4.95 |
| lstm_v4 | ALL | 20415 | 67.47 | 16.90 | -5.44 | 77.65 | 34.05 | 81.82 | 3.80 |
ALL_MAIN = Hà Nội+TP.HCM (so vòng trước), ALL = 5 thành phố. VN_AQI dự báo chỉ từ PM2.5/PM10/O3 nên là cận dưới của VN_AQI đủ 6 chất.

## Quantile TFT v4 (test)
| city | target | horizon_h | n | pinball_q10 | pinball_q50 | pinball_q90 | coverage_10_90_pct | interval_width_mean |
|---|---|---|---|---|---|---|---|---|
| HaNoi | pm2_5 | 24 | 1360 | 3.00 | 7.65 | 4.46 | 63.82 | 35.78 |
| HaNoi | pm2_5 | 48 | 1360 | 3.03 | 7.73 | 4.58 | 63.75 | 35.55 |
| HaNoi | pm2_5 | 72 | 1360 | 3.06 | 7.80 | 4.70 | 63.01 | 35.46 |
| HoChiMinh | pm2_5 | 24 | 1360 | 1.67 | 4.26 | 2.38 | 67.57 | 22.30 |
| HoChiMinh | pm2_5 | 48 | 1360 | 1.70 | 4.33 | 2.43 | 67.50 | 22.19 |
| HoChiMinh | pm2_5 | 72 | 1360 | 1.71 | 4.37 | 2.44 | 67.06 | 22.13 |
| DaNang | pm2_5 | 24 | 1360 | 1.52 | 3.27 | 1.77 | 63.31 | 15.60 |
| DaNang | pm2_5 | 48 | 1360 | 1.55 | 3.30 | 1.80 | 62.57 | 15.60 |
| DaNang | pm2_5 | 72 | 1360 | 1.56 | 3.31 | 1.80 | 62.79 | 15.67 |
| HaiPhong | pm2_5 | 24 | 1360 | 1.67 | 4.61 | 2.77 | 67.28 | 21.72 |
| HaiPhong | pm2_5 | 48 | 1360 | 1.69 | 4.67 | 2.85 | 67.35 | 21.67 |
| HaiPhong | pm2_5 | 72 | 1360 | 1.70 | 4.72 | 2.91 | 66.99 | 21.67 |
| CanTho | pm2_5 | 24 | 1361 | 2.20 | 5.84 | 3.07 | 70.32 | 32.74 |
| CanTho | pm2_5 | 48 | 1361 | 2.24 | 5.85 | 3.09 | 70.39 | 32.70 |
| CanTho | pm2_5 | 72 | 1361 | 2.27 | 5.90 | 3.11 | 70.17 | 32.74 |
| HaNoi | pm10 | 24 | 1360 | 2.89 | 7.74 | 4.63 | 65.66 | 37.17 |
| HaNoi | pm10 | 48 | 1360 | 2.92 | 7.84 | 4.72 | 65.44 | 36.96 |
| HaNoi | pm10 | 72 | 1360 | 2.94 | 7.94 | 4.83 | 64.49 | 36.89 |
| HoChiMinh | pm10 | 24 | 1360 | 1.87 | 4.62 | 2.45 | 65.51 | 23.84 |
| HoChiMinh | pm10 | 48 | 1360 | 1.89 | 4.70 | 2.50 | 64.71 | 23.72 |
| HoChiMinh | pm10 | 72 | 1360 | 1.91 | 4.73 | 2.50 | 64.41 | 23.65 |
| DaNang | pm10 | 24 | 1360 | 1.62 | 3.53 | 1.81 | 65.07 | 16.89 |
| DaNang | pm10 | 48 | 1360 | 1.64 | 3.56 | 1.84 | 65.07 | 16.91 |
| DaNang | pm10 | 72 | 1360 | 1.65 | 3.56 | 1.83 | 64.78 | 17.00 |
| HaiPhong | pm10 | 24 | 1360 | 1.71 | 4.71 | 2.64 | 70.51 | 24.72 |
| HaiPhong | pm10 | 48 | 1360 | 1.74 | 4.79 | 2.73 | 70.81 | 24.68 |
| HaiPhong | pm10 | 72 | 1360 | 1.75 | 4.84 | 2.78 | 70.29 | 24.69 |
| CanTho | pm10 | 24 | 1361 | 2.16 | 5.63 | 3.03 | 69.65 | 30.75 |
| CanTho | pm10 | 48 | 1361 | 2.18 | 5.66 | 3.05 | 67.67 | 30.59 |
| CanTho | pm10 | 72 | 1361 | 2.20 | 5.67 | 3.08 | 68.33 | 30.53 |
| HaNoi | ozone | 24 | 1360 | 4.64 | 10.86 | 4.88 | 72.79 | 60.17 |
| HaNoi | ozone | 48 | 1360 | 4.73 | 11.01 | 4.89 | 72.94 | 60.31 |
| HaNoi | ozone | 72 | 1360 | 4.74 | 11.04 | 4.93 | 72.06 | 60.49 |
| HoChiMinh | ozone | 24 | 1360 | 2.96 | 7.26 | 3.60 | 80.07 | 44.83 |
| HoChiMinh | ozone | 48 | 1360 | 3.01 | 7.32 | 3.65 | 80.07 | 44.99 |
| HoChiMinh | ozone | 72 | 1360 | 3.01 | 7.34 | 3.66 | 79.78 | 45.16 |
| DaNang | ozone | 24 | 1360 | 7.06 | 13.20 | 5.97 | 67.13 | 64.20 |
| DaNang | ozone | 48 | 1360 | 7.35 | 13.60 | 6.19 | 67.21 | 64.34 |
| DaNang | ozone | 72 | 1360 | 7.54 | 13.79 | 6.26 | 66.18 | 64.61 |
| HaiPhong | ozone | 24 | 1360 | 4.22 | 9.35 | 4.52 | 67.72 | 45.52 |
| HaiPhong | ozone | 48 | 1360 | 4.38 | 9.59 | 4.63 | 65.74 | 45.58 |
| HaiPhong | ozone | 72 | 1360 | 4.44 | 9.68 | 4.66 | 65.22 | 45.68 |
| CanTho | ozone | 24 | 1361 | 2.43 | 6.25 | 3.11 | 79.21 | 39.03 |
| CanTho | ozone | 48 | 1361 | 2.49 | 6.40 | 3.14 | 78.55 | 39.12 |
| CanTho | ozone | 72 | 1361 | 2.54 | 6.50 | 3.18 | 77.88 | 39.21 |

## Variable importance TFT v4 — encoder_variables (top 15)
| variable | importance | importance_share_pct |
|---|---|---|
| day_of_week | 1070.24 | 14.99 |
| pm2_5 | 1014.50 | 14.21 |
| ozone | 771.80 | 10.81 |
| wind_gusts_10m | 511.33 | 7.16 |
| relative_time_idx | 352.74 | 4.94 |
| pm10 | 297.87 | 4.17 |
| dew_point_2m | 194.00 | 2.72 |
| is_weekend | 168.33 | 2.36 |
| wind_dir_cos | 143.64 | 2.01 |
| month | 129.52 | 1.81 |
| fc_temperature_2m | 124.00 | 1.74 |
| hour_sin | 117.55 | 1.65 |
| aerosol_optical_depth | 115.07 | 1.61 |
| dust | 114.57 | 1.60 |
| fc_precipitation | 110.85 | 1.55 |

## Variable importance TFT v4 — decoder_variables (top 15)
| variable | importance | importance_share_pct |
|---|---|---|
| fc_wind_dir_cos | 792.34 | 11.10 |
| hour_sin | 730.14 | 10.22 |
| hour_cos | 685.02 | 9.59 |
| time_idx | 632.22 | 8.85 |
| fc_wind_speed_10m | 493.59 | 6.91 |
| fc_wind_dir_sin | 490.96 | 6.88 |
| fc_cloud_cover | 407.39 | 5.70 |
| fc_relative_humidity_2m | 402.60 | 5.64 |
| fc_surface_pressure | 310.07 | 4.34 |
| fc_dew_point_2m | 292.01 | 4.09 |
| fc_shortwave_radiation | 265.74 | 3.72 |
| fc_wind_gusts_10m | 261.97 | 3.67 |
| dow_cos | 254.45 | 3.56 |
| dow_sin | 249.92 | 3.50 |
| fc_temperature_2m | 189.50 | 2.65 |

## Variable importance TFT v4 — static_variables (top 15)
| variable | importance | importance_share_pct |
|---|---|---|
| pm10_center | 1807.65 | 25.31 |
| ozone_scale | 1247.55 | 17.47 |
| city | 1210.34 | 16.95 |
| ozone_center | 1150.05 | 16.10 |
| pm10_scale | 379.32 | 5.31 |
| pm2_5_scale | 323.93 | 4.54 |
| pm2_5_center | 301.94 | 4.23 |
| longitude | 265.86 | 3.72 |
| latitude | 252.48 | 3.54 |
| encoder_length | 201.88 | 2.83 |

## Kiểm tra chỉ tiêu PM2.5 mốc 24h trên test (Hà Nội + TP.HCM)
| model | city | MAE | MAE_le_15 | MAPE_pct | MAPE_le_12 |
|---|---|---|---|---|---|
| lstm_v4 | HaNoi | 14.79 | ĐẠT | 36.59 | chưa đạt |
| tft_v4 | HaNoi | 15.29 | chưa đạt | 40.66 | chưa đạt |
| lstm | HaNoi | 16.62 | chưa đạt | 39.53 | chưa đạt |
| lstm_v3 | HaNoi | 16.76 | chưa đạt | 39.82 | chưa đạt |
| ensemble_v3 | HaNoi | 16.84 | chưa đạt | 39.84 | chưa đạt |
| persistence | HaNoi | 17.56 | chưa đạt | 45.99 | chưa đạt |
| tft_v2 | HaNoi | 17.73 | chưa đạt | 48.18 | chưa đạt |
| tft_v3 | HaNoi | 18.04 | chưa đạt | 42.70 | chưa đạt |
| itransformer | HaNoi | 18.29 | chưa đạt | 44.26 | chưa đạt |
| tft_v1 | HaNoi | 18.54 | chưa đạt | 47.85 | chưa đạt |
| arima | HaNoi | 22.88 | chưa đạt | 41.01 | chưa đạt |
| seasonal_naive_weekly | HaNoi | 26.05 | chưa đạt | 70.20 | chưa đạt |
| lstm_v4 | HoChiMinh | 7.78 | ĐẠT | 28.28 | chưa đạt |
| itransformer | HoChiMinh | 7.89 | ĐẠT | 27.59 | chưa đạt |
| tft_v3 | HoChiMinh | 7.98 | ĐẠT | 30.30 | chưa đạt |
| lstm_v3 | HoChiMinh | 8.08 | ĐẠT | 28.77 | chưa đạt |
| tft_v1 | HoChiMinh | 8.41 | ĐẠT | 30.58 | chưa đạt |
| persistence | HoChiMinh | 8.42 | ĐẠT | 31.15 | chưa đạt |
| tft_v4 | HoChiMinh | 8.52 | ĐẠT | 31.68 | chưa đạt |
| lstm | HoChiMinh | 8.55 | ĐẠT | 32.69 | chưa đạt |
| tft_v2 | HoChiMinh | 8.71 | ĐẠT | 35.71 | chưa đạt |
| arima | HoChiMinh | 10.51 | ĐẠT | 32.14 | chưa đạt |
| seasonal_naive_weekly | HoChiMinh | 11.21 | ĐẠT | 43.73 | chưa đạt |

## Chỉ tiêu PM2.5 24h vòng 4 — đủ 5 thành phố
| model | city | MAE | MAE_le_15 | MAPE_pct | MAPE_le_12 |
|---|---|---|---|---|---|
| lstm_v4 | CanTho | 8.40 | ĐẠT | 29.34 | chưa đạt |
| tft_v4 | CanTho | 11.68 | ĐẠT | 49.96 | chưa đạt |
| lstm_v4 | DaNang | 5.92 | ĐẠT | 44.47 | chưa đạt |
| tft_v4 | DaNang | 6.54 | ĐẠT | 54.33 | chưa đạt |
| lstm_v4 | HaNoi | 14.79 | ĐẠT | 36.59 | chưa đạt |
| tft_v4 | HaNoi | 15.29 | chưa đạt | 40.66 | chưa đạt |
| lstm_v4 | HaiPhong | 8.84 | ĐẠT | 38.34 | chưa đạt |
| tft_v4 | HaiPhong | 9.23 | ĐẠT | 42.15 | chưa đạt |
| lstm_v4 | HoChiMinh | 7.78 | ĐẠT | 28.28 | chưa đạt |
| tft_v4 | HoChiMinh | 8.52 | ĐẠT | 31.68 | chưa đạt |

## Quyết định forecast cho app
- Validation MAE Hà Nội+TP.HCM: TFT v1 17.700; vòng 4: tft_v4 15.777, lstm_v4 15.611.
- Model vòng 4 tốt nhất: lstm_v4; THẮNG mốc v1.
- Không tự ý thay file forecast app trong stage này; quyết định sau kiểm chứng. Forecast v4 tính từ mốc cuối dataset lịch sử, không phải thời gian thực.

## Giới hạn
- Dữ liệu lưới mô hình Open-Meteo/CAMS/ERA5 đại diện cấp thành phố, không phải trạm đo, không dự báo theo quận/huyện.
- fc_* là dự báo previous_day3 (phát hành 72h trước giờ đích): đúng thông tin có tại gốc dự báo nhưng kém chính xác hơn dự báo phát hành sát giờ đích; vận hành thật có thể dùng bản dự báo mới nhất cho từng mốc.
- Train từ 2024 nên ngắn hơn vòng 1-3; đổi lại mọi mẫu đủ fc_* và 5 chuỗi thành phố giúp static/embedding học tốt hơn.
- MAPE từng giờ cao một phần vì nồng độ có giờ gần 0; đọc kèm MAE/RMSE/sMAPE.
