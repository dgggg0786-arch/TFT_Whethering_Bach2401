# TFT dự báo chất lượng không khí

Dự báo PM2.5/PM10/O3 tại 24/48/72 giờ cho Hà Nội, TP.HCM, Đà Nẵng, Hải Phòng,
Cần Thơ bằng Temporal Fusion Transformer, so sánh với LSTM, ARIMA,
iTransformer và baseline. Dữ liệu một nguồn Open-Meteo (CAMS + ERA5 +
Previous Runs), biến dự báo thời tiết `fc_*` previous_day3 đưa vào decoder
(known-future, không leakage). Kết quả vòng 4: `results/THONG_KE_VONG4.md`.

## Cấu trúc code (mỗi thuật toán một file train)

| File | Vai trò |
|---|---|
| `src/main.py` | Điểm vào chính: download / app / report / train |
| `src/common.py` | Helper dùng chung: hằng số giao thức, VN_AQI, dữ liệu, metrics, đánh giá |
| `src/download_data.py` | Tải dữ liệu 5 thành phố + `fc_*` từ Open-Meteo |
| `src/train_tft.py` | TFT: Optuna tìm siêu tham số + TFT final |
| `src/train_lstm.py` | LSTM so sánh (encoder 168h + nhánh fc decoder, 3 seed) |
| `src/train_arima.py` | ARIMA đơn biến từng thành phố × chất |
| `src/train_itransformer.py` | iTransformer so sánh |
| `src/baselines.py` | Persistence + seasonal naive |
| `src/report.py` | Báo cáo thống kê, VN_AQI, chỉ tiêu, quyết định forecast app |
| `app/template.html` | Mẫu giao diện app; `app/index.html` là bản đã sinh |

Code các vòng 1–4 trước khi gộp nằm ở `archive_src_before_merge/` (chỉ để
đối chiếu lịch sử, không chạy trực tiếp).

## Lệnh chạy chính

```bash
pip install -r requirements.txt
python src/main.py download            # tải dữ liệu (5 thành phố, từ 2024)
python src/main.py train tft-optuna    # Optuna 8 trial
python src/main.py train tft           # TFT final
python src/main.py train lstm          # LSTM so sánh
python src/main.py train itransformer  # iTransformer (giao thức vòng 2)
python src/main.py train arima         # ARIMA (giao thức vòng 2)
python src/main.py train baselines     # persistence + seasonal naive
python src/main.py report              # results/THONG_KE_VONG4.md
python src/main.py app                 # app/index.html (forecast TFT v4)
```

Train TFT/LSTM nên chạy GPU (Colab T4); ARIMA/iTransformer/baseline giữ giao
thức 2 thành phố vòng 2 để đối chiếu kết quả đã báo cáo.

## Giới hạn đã biết

- Dữ liệu lưới mô hình Open-Meteo đại diện cấp thành phố, không phải trạm đo,
  không dự báo theo quận/huyện.
- Chỉ tiêu MAPE ≤12% ở mốc 24h chưa đạt ở mọi model (tốt nhất khoảng
  28–37% tùy thành phố/model) — chấp nhận là thiếu sót của bài toán; MAE
  PM2.5 ≤15 µg/m³ đạt ở TP.HCM mọi model và ở Hà Nội với LSTM v4 (14,79).
- Forecast app tính từ mốc cuối dataset lịch sử, không phải thời gian thực.

## Gói bàn giao

Giải nén, vào thư mục `tft-air-quality`, cài `pip install -r requirements.txt` (Python 3.11/3.12), chạy `python src/main.py app` hoặc mở `app/index.html`. Notebook Colab ở `notebooks/TFT_train_colab.ipynb`. Train TFT/LSTM nên dùng GPU Colab T4.
