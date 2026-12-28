# Đề tài: Temporal Fusion Transformer cho dự báo chất lượng không khí đa bước

Dự báo PM2.5, PM10, O3 tại Hà Nội và TP.HCM trong 24/48/72 giờ tới bằng TFT,
so sánh với LSTM, ARIMA và iTransformer; tối ưu siêu tham số bằng Optuna;
giải thích mô hình qua variable importance và attention.

---

## 1. Trả lời nhanh các ý chính của đề tài

| Câu hỏi | Trả lời |
|---|---|
| Đề tài này để làm gì? | Xây dựng mô hình học sâu dự báo nồng độ PM2.5, PM10, O3 theo giờ cho 72 giờ tới tại Hà Nội và TP.HCM, từ đó tính mức ô nhiễm VN_AQI dự báo và cảnh báo sớm, thay vì chỉ biết chất lượng không khí ở hiện tại. |
| Làm xong dùng ở đâu? | Dashboard/app cảnh báo chất lượng không khí cho người dân; hỗ trợ trường học, bệnh viện, người nhạy cảm (hen suyễn, người già, trẻ em) lên kế hoạch hoạt động ngoài trời; hỗ trợ cơ quan môi trường và quản lý giao thông đô thị ra quyết định sớm (hạn chế xe, phun nước giảm bụi, thông báo phòng tránh). |
| Chức năng là gì, đáp ứng yêu cầu gì? | (1) Nhập chuỗi 7 ngày gần nhất của 19 trường đo, xuất dự báo từng giờ cho 72 giờ tới kèm khoảng tin cậy (quantile 0.1/0.5/0.9); (2) quy đổi dự báo sang VN_AQI và mức cảnh báo (Tốt/Trung bình/Kém/Xấu/Rất xấu/Nguy hại); (3) chỉ ra biến nào và thời điểm quá khứ nào ảnh hưởng nhất tới dự báo (variable importance + attention); (4) so sánh công bằng với LSTM, ARIMA, iTransformer trên cùng tập test. |
| Dữ liệu gồm những gì, mấy trường? | **19 trường đo chính**: 9 biến ô nhiễm/khí quyển (PM2.5, PM10, O3, NO2, SO2, CO, bụi dust, độ sâu quang học aerosol, chỉ số UV) + 10 biến khí tượng (nhiệt độ, độ ẩm, điểm sương, áp suất, mây che phủ, tốc độ gió, hướng gió, gió giật, lượng mưa, bức xạ mặt trời). TFT nhận tổng cộng 32 biến đầu vào khi cộng static và đặc trưng lịch. Cộng thêm trường định danh/thời gian (thành phố, tọa độ, timestamp) và đặc trưng lịch suy ra từ thời gian (giờ, thứ, tháng, cuối tuần, sin/cos chu kỳ). |
| Dữ liệu lấy ở đâu? | **Một nguồn duy nhất: Open-Meteo** (miễn phí, không cần API key). Hai endpoint của cùng nhà cung cấp, cùng tọa độ, cùng múi giờ Asia/Ho_Chi_Minh, ghép theo timestamp: Air Quality API (mô hình CAMS) cho 9 biến ô nhiễm/khí quyển và Historical Weather API (ERA5 reanalysis) cho 10 biến khí tượng. |
| Thuật toán gì dùng ở đâu? | TFT là mô hình chính (dự báo đa bước + giải thích); Optuna tìm siêu tham số cho TFT; LSTM/ARIMA/iTransformer là mô hình đối chứng; công thức VN_AQI (Quyết định 1459/QĐ-TCMT) quy đổi nồng độ thành mức ô nhiễm; quantile loss cho khoảng dự báo. Chi tiết ở mục 4. |

---

## 2. Dữ liệu

### 2.1. Vì sao chọn Open-Meteo và vì sao chỉ một nguồn

- Dữ liệu trạm quan trắc mặt đất ở Việt Nam (WAQI, IQAir, cổng dữ liệu địa phương) thường
  **lúc có lúc không**: trạm ngừng đo, đổi vị trí, thiếu từng chất khác nhau theo thời gian.
  TFT cần chuỗi giờ liên tục, đều đặn; dữ liệu đứt quãng làm hỏng cửa sổ encoder/decoder.
- Open-Meteo cung cấp chuỗi **giờ liên tục** từ mô hình CAMS (khí quyển) và ERA5 (khí tượng),
  cùng hệ tọa độ và múi giờ, nên hai nhóm biến khớp nhau theo từng giờ mà không cần
  nội suy chéo giữa các nguồn khác nhau.
- **Đã kiểm chứng thực tế** (script `src/download_data.py`, tải ngày 15/12/2026):
  Hà Nội (21.0285, 105.8542) và TP.HCM (10.8231, 106.6297),
  từ 2023-01-01 01:00 đến 2026-12-09 23:00, mỗi thành phố **34.535 giờ**,
  tổng **69.070 dòng**, **0% giá trị thiếu ở cả 19 biến**, không trùng timestamp,
  không đứt quãng giờ. File: `data/air_quality_hanoi_hcmc_hourly.csv`,
  báo cáo kiểm chứng: `data/data_quality_report.json`.
  Biến `boundary_layer_height` đã bị loại có chủ đích vì thiếu liên tục 6 tháng đầu 2024
  (12,6% số giờ) — giữ nguyên tắc chỉ dùng trường nhất quán theo thời gian, không nội suy
  qua quãng dài. Mọi trường còn lại đều đủ 100% số giờ.
- Thống kê nhanh: PM2.5 trung bình Hà Nội 45,5 µg/m³ (p95 = 102,9), TP.HCM 26,6 µg/m³
  (p95 = 54,2). Theo VN_AQI tính từ dữ liệu: Hà Nội chỉ 21,2% số giờ ở mức Tốt,
  10,1% ở mức Xấu; TP.HCM 55,3% Tốt, 0,6% Xấu. Chất quyết định AQI là PM2.5
  trong ~92% số giờ ở cả hai thành phố, còn lại chủ yếu là O3.

### 2.2. Mười chín trường dữ liệu và vai trò trong TFT

| # | Trường | Đơn vị | Nhóm | Vai trò trong TFT |
|---|---|---|---|---|
| 1 | `pm2_5` | µg/m³ | Ô nhiễm | **Target** + biến quá khứ |
| 2 | `pm10` | µg/m³ | Ô nhiễm | **Target** + biến quá khứ |
| 3 | `ozone` (O3) | µg/m³ | Ô nhiễm | **Target** + biến quá khứ |
| 4 | `nitrogen_dioxide` (NO2) | µg/m³ | Ô nhiễm | Biến quá khứ; đại diện phát thải giao thông |
| 5 | `sulphur_dioxide` (SO2) | µg/m³ | Ô nhiễm | Biến quá khứ; đại diện phát thải công nghiệp/đốt nhiên liệu |
| 6 | `carbon_monoxide` (CO) | µg/m³ | Ô nhiễm | Biến quá khứ; đại diện đốt cháy không hoàn toàn/giao thông |
| 7 | `temperature_2m` | °C | Khí tượng | Biến quá khứ; ảnh hưởng phản ứng tạo O3, nghịch nhiệt |
| 8 | `relative_humidity_2m` | % | Khí tượng | Biến quá khứ; hạt bụi hút ẩm, sương mù |
| 9 | `wind_speed_10m` | km/h | Khí tượng | Biến quá khứ; khuếch tán, cuốn trôi chất ô nhiễm |
| 10 | `precipitation` | mm | Khí tượng | Biến quá khứ; mưa rửa trôi bụi |
| 11 | `dust` | µg/m³ | Khí quyển | Biến quá khứ; bụi khoáng/bụi đường |
| 12 | `aerosol_optical_depth` | — | Khí quyển | Biến quá khứ; độ mờ khí quyển, liên quan PM |
| 13 | `uv_index` | chỉ số | Khí quyển | Biến quá khứ; bức xạ UV thúc đẩy tạo O3 |
| 14 | `dew_point_2m` | °C | Khí tượng | Biến quá khứ; độ ẩm tuyệt đối, sương mù |
| 15 | `surface_pressure` | hPa | Khí tượng | Biến quá khứ; hệ thống áp cao/thấp, nghịch nhiệt |
| 16 | `cloud_cover` | % | Khí tượng | Biến quá khứ; mây che nắng, giảm quang hóa O3 |
| 17 | `wind_direction_10m` | độ | Khí tượng | Biến quá khứ, mã hóa sin/cos; hướng vận chuyển chất ô nhiễm |
| 18 | `wind_gusts_10m` | km/h | Khí tượng | Biến quá khứ; khuếch tán mạnh theo đợt |
| 19 | `shortwave_radiation` | W/m² | Khí tượng | Biến quá khứ; năng lượng mặt trời cho phản ứng tạo O3 |

Trường phụ trợ (không tính vào 19 trường đo): `city`, `latitude`, `longitude` (static),
`timestamp`, `time_idx`, và đặc trưng lịch `hour`, `day_of_week`, `month`, `is_weekend`,
`hour_sin/cos`, `dow_sin/cos` (known-future, vì lịch tương lai biết chắc).

### 2.3. Hai điểm cần nói rõ khi bảo vệ

1. **Đây là dữ liệu mô hình lưới, không phải số đo tại trạm.** Ngoài châu Âu, CAMS toàn cầu
   có độ phân giải ~40 km, ERA5 ~25 km; giá trị là ước lượng cho ô lưới chứa thành phố,
   mượt hơn số đo tại một điểm quan trắc. Ưu điểm: liên tục, nhất quán, đủ dài để train TFT.
   Hạn chế: không thay thế số liệu quan trắc chính thức; nếu triển khai thật cần hiệu chỉnh
   (bias correction) theo trạm mặt đất. Nói rõ điểm này thể hiện hiểu dữ liệu, không giấu.
2. **Không có dữ liệu giao thông trực tiếp.** Không tồn tại nguồn giao thông theo giờ,
   liên tục nhiều năm, miễn phí cho Hà Nội/TP.HCM mà khớp với chuỗi trên. Đề tài thay bằng
   biến đại diện (proxy): NO2 và CO (khí thải xe), cộng đặc trưng giờ cao điểm/thứ trong tuần.
   Đây là lựa chọn có chủ đích để giữ tính nhất quán một nguồn, không phải thiếu sót.

---

## 3. Công thức tính mức ô nhiễm VN_AQI từ dữ liệu

Áp dụng Quyết định 1459/QĐ-TCMT (12/11/2019) của Tổng cục Môi trường.
Cài đặt sẵn trong `src/vn_aqi.py`, đã chạy trên toàn bộ dataset
(cột `vn_aqi`, `vn_aqi_level`, `dominant_pollutant`).

**Bước 1 — NowCast cho PM2.5 và PM10** (trung bình có trọng số 12 giờ gần nhất,
giờ càng gần trọng số càng lớn). Gọi c1 là giờ hiện tại, c12 là 12 giờ trước:

- w\* = Cmin / Cmax (giá trị nhỏ nhất / lớn nhất trong 12 giờ)
- w = 0,5 nếu w\* ≤ 0,5; ngược lại w = w\*
- NowCast = Σ w^(i−1)·ci / Σ w^(i−1), i = 1..12
- Chỉ tính khi có ít nhất 2 trong 3 giờ gần nhất; giờ thiếu dữ liệu lấy trọng số 0.

**Bước 2 — AQI của từng chất** bằng nội suy tuyến tính giữa hai mốc breakpoint kề nhau.
PM dùng giá trị NowCast, O3/NO2/SO2/CO dùng nồng độ giờ:

```
AQIx = (I[i+1] − I[i]) / (BP[i+1] − BP[i]) × (C − BP[i]) + I[i]
```

Bảng mốc BP (µg/m³) ứng với mức AQI I = 0, 50, 100, 150, 200, 300, 400, 500:

| Chất | BP theo từng mức I |
|---|---|
| PM2.5 | 0, 25, 50, 80, 150, 250, 350, 500 |
| PM10 | 0, 50, 150, 250, 350, 420, 500, 600 |
| O3 (1 giờ) | 0, 160, 200, 300, 400, 800, 1000, 1200 |
| NO2 | 0, 100, 200, 700, 1200, 2350, 3100, 3850 |
| SO2 | 0, 125, 350, 550, 800, 1600, 2100, 2630 |
| CO | 0, 10000, 30000, 45000, 60000, 90000, 120000, 150000 |

**Bước 3 — VN_AQI giờ = max(AQI của 6 chất)**, làm tròn số nguyên; chất đạt max là
chất ô nhiễm chính (dominant pollutant). Phân mức: 0–50 Tốt, 51–100 Trung bình,
101–150 Kém, 151–200 Xấu, 201–300 Rất xấu, 301–500 Nguy hại.

**Ví dụ tính tay:** NowCast PM2.5 = 65 µg/m³ nằm giữa BP 50 (I=100) và 80 (I=150)
→ AQI_PM2.5 = 100 + (50/30)×(65−50) = 125. O3 = 180 µg/m³ nằm giữa 160 (I=50) và
200 (I=100) → AQI_O3 = 50 + (50/40)×(180−160) = 75. NO2 = 90 → AQI = 45.
VN_AQI = max(125, 75, 45, ...) = **125, mức Kém, chất chính PM2.5**.

**Lưu ý khi dự báo:** mô hình chỉ dự báo PM2.5, PM10, O3 nên VN_AQI dự báo tính từ
3 chất này là **cận dưới** của VN_AQI đầy đủ 6 chất (trong dữ liệu lịch sử, PM2.5 hoặc O3
đã là chất chính trong >99% số giờ nên sai lệch rất nhỏ). NowCast tương lai được tính
bằng cách nối chuỗi PM dự báo vào sau chuỗi quan trắc quá khứ.

---

## 4. Thuật toán dùng ở đâu

| Khâu | Thuật toán/công cụ | Vai trò |
|---|---|---|
| Thu thập, kiểm chứng dữ liệu | Open-Meteo API + pandas (ép lưới giờ, đếm thiếu/trùng) | Bảo đảm chuỗi liên tục, một nguồn, một múi giờ |
| Tính mức ô nhiễm | VN_AQI: NowCast + nội suy breakpoint (QĐ 1459) | Nhãn mức cảnh báo từ 6 chất; đầu ra cho người dùng |
| **Dự báo chính** | **Temporal Fusion Transformer** (PyTorch Forecasting) | Dự báo đa bước 72h cho 3 chất cùng lúc, kèm quantile và giải thích |
| Tối ưu siêu tham số | Optuna (TPE) trên tập validation | Tìm learning rate, hidden size, dropout, số attention head... |
| Đối chứng 1 | ARIMA (statsmodels) | Baseline thống kê cổ điển, từng chất từng thành phố |
| Đối chứng 2 | LSTM (seq2seq) | Baseline học sâu tuần tự, không có attention chọn biến |
| Đối chứng 3 | iTransformer | Transformer đảo chiều: mỗi biến là một token, attention giữa các biến |
| Đánh giá | MAE, RMSE, MAPE, sMAPE theo mốc 24/48/72h, tách theo thành phố và chất | So sánh công bằng, cùng tập test, cùng cửa sổ dự báo |

### Vì sao TFT hợp bài toán này (phần cốt lõi khi bảo vệ)

TFT tách đầu vào đúng theo bản chất dữ liệu dự báo, mỗi loại một đường xử lý riêng:

- **Static covariates** (`city`, tọa độ): static encoder tạo vector ngữ cảnh điều kiện hóa
  toàn bộ mô hình — cùng một mô hình học chung cho Hà Nội và TP.HCM nhưng vẫn phân biệt
  được chế độ ô nhiễm của từng thành phố.
- **Known-future inputs** (giờ, thứ, tháng, cuối tuần): đưa vào cả encoder và decoder,
  vì lịch tương lai biết chắc; mô hình học được chu kỳ ngày (giờ cao điểm, O3 đỉnh buổi chiều)
  và chu kỳ tuần.
- **Unknown/past inputs** (19 trường đo, hướng gió mã hóa sin/cos thành 20 đầu vào số): chỉ vào encoder. Khí tượng tương lai thật
  **không** được đưa vào decoder vì lúc dự báo thật không ai biết trước — đưa vào là
  rò rỉ dữ liệu (leakage) và kết quả test sẽ đẹp giả tạo. Đây là lỗi phổ biến nhất của
  các bài làm tương tự, tránh được là điểm cộng lớn.
- **Variable Selection Network** học trọng số cho từng biến tại từng thời điểm
  → chính là **variable importance** để giải thích (ví dụ: gió và độ ẩm quan trọng với PM2.5
  ở Hà Nội mùa đông; nhiệt độ quan trọng với O3 buổi chiều).
- **LSTM encoder–decoder** nắm phụ thuộc ngắn hạn; **interpretable multi-head attention**
  nắm phụ thuộc dài hạn và cho biết mô hình "nhìn" vào thời điểm quá khứ nào cho từng mốc dự báo.
- **Quantile loss** (0,1/0,5/0,9) cho khoảng dự báo thay vì một con số duy nhất —
  quan trọng cho cảnh báo: cận trên 0,9 vượt ngưỡng Kém là tín hiệu phòng tránh sớm.
- Dự báo **trực tiếp cả 72 bước một lần** (multi-horizon), không đệ quy từng bước
  như ARIMA/LSTM cổ điển nên lỗi không tích lũy theo horizon.

Khác biệt với đối chứng: ARIMA chỉ dùng lịch sử của chính chất đó, không dùng biến ngoại sinh;
LSTM dùng được biến ngoại sinh nhưng không chọn biến, không giải thích được, thường đệ quy;
iTransformer attention giữa các biến rất mạnh về tương quan chéo nhưng không phân biệt
static/known-future/unknown và không có cơ chế giải thích tích hợp như TFT.

---

## 5. Thiết kế thí nghiệm và yêu cầu kỹ thuật

- **Chia theo thời gian, không xáo trộn:** train đến 2025-06-30, validation
  2025-07-01 → 2025-12-31 (chọn siêu tham số, early stopping), test từ 2026-01-01.
  Chuẩn hóa (GroupNormalizer theo thành phố) chỉ fit trên train.
- **Cửa sổ:** encoder 168 giờ (7 ngày), decoder 72 giờ; báo cáo metric tại mốc
  đúng 24h, 48h, 72h (và có thể trung bình theo khối 1–24, 25–48, 49–72).
- **Baseline đã chạy thật** (`src/baselines.py`, kết quả `results/baseline_metrics.csv`,
  tập test 2026, mốc 24h): persistence (giữ nguyên giá trị hiện tại) cho PM2.5 đạt
  MAE 18,2 µg/m³, MAPE 46,7% ở Hà Nội; MAE 8,5, MAPE 31,6% ở TP.HCM.
- **Nhận định trung thực về chỉ tiêu:** MAE ≤ 15 µg/m³ cho PM2.5 ở mốc 24h là khả thi
  (TFT chỉ cần thắng persistence ở Hà Nội và giữ phong độ ở TP.HCM).
  Ngược lại **MAPE ≤ 12% cho dự báo từng giờ là rất khó**: ngay cả baseline persistence
  đã ở mức 32–47% vì nồng độ giờ biến động mạnh và MAPE thổi phồng khi nồng độ thấp.
  Cách xử lý đúng khi làm bài: giữ MAPE làm chỉ tiêu báo cáo nhưng bổ sung sMAPE/MAE/RMSE,
  và nếu giảng viên yêu cầu cứng 12% thì đề xuất đánh giá thêm trên **trung bình ngày**
  của PM2.5 (chuỗi mượt hơn nhiều) hoặc nêu rõ 12% là mục tiêu phấn đấu sau khi bổ sung
  dự báo khí tượng tương lai (weather forecast) làm known-future. Không nên hứa chắc
  đạt 12% trước khi train xong.

---

## 6. Sản phẩm đã chuẩn bị sẵn trong thư mục này

```
tft-air-quality/
├── DE_CUONG_VA_HUONG_DAN.md          # file này
├── requirements.txt
├── data/
│   ├── air_quality_hanoi_hcmc_hourly.csv   # 69.070 dòng, 19 trường đo + lịch + VN_AQI
│   └── data_quality_report.json            # kiểm chứng thiếu/trùng/thống kê
├── src/
│   ├── download_data.py   # tải + kiểm chứng + tính VN_AQI (chạy lại được)
│   ├── vn_aqi.py          # công thức VN_AQI theo QĐ 1459
│   ├── baselines.py       # persistence + seasonal naive (đã chạy, có kết quả)
│   └── train_tft.py       # TFT đa mục tiêu + Optuna + variable importance (cần GPU/Colab)
└── results/
    └── baseline_metrics.csv
```

Chưa làm: train TFT/LSTM/iTransformer/ARIMA và bảng so sánh cuối cùng
(cần máy GPU, khuyến nghị Google Colab; code TFT đã viết sẵn theo đúng thiết kế ở mục 4–5).

## 7. Dàn ý báo cáo bài tập lớn

1. Giới thiệu: bài toán, ứng dụng cảnh báo, mục tiêu và chỉ tiêu.
2. Cơ sở lý thuyết: chuỗi thời gian đa biến, TFT (VSN, GRN, static encoder, attention,
   quantile loss), LSTM, ARIMA, iTransformer, VN_AQI.
3. Dữ liệu: nguồn Open-Meteo, 19 trường đo, kiểm chứng nhất quán, EDA (chu kỳ ngày/tuần/mùa,
   tương quan gió–PM2.5, nhiệt độ–O3), tiền xử lý và chống leakage.
4. Phương pháp: thiết kế đầu vào TFT, chia train/val/test, Optuna, các mô hình đối chứng.
5. Kết quả: bảng MAE/RMSE/MAPE/sMAPE theo mốc 24/48/72h × thành phố × chất;
   biểu đồ dự báo vs thực tế; variable importance và attention; ví dụ cảnh báo VN_AQI.
6. Thảo luận: vì sao TFT thắng/thua ở từng mốc, hạn chế dữ liệu mô hình lưới,
   hướng phát triển (hiệu chỉnh theo trạm, thêm dự báo khí tượng, thêm thành phố).
7. Kết luận và tài liệu tham khảo.

## 8. Câu hỏi giảng viên dễ hỏi và cách trả lời ngắn

- *Vì sao không lấy dữ liệu trạm quan trắc thật?* — Trạm ở Việt Nam đứt quãng, thiếu chất
  không đều, không đủ chuỗi giờ liên tục nhiều năm cho TFT; dữ liệu mô hình CAMS/ERA5
  nhất quán một nguồn, đổi lại phải thừa nhận độ phân giải lưới và hướng hiệu chỉnh sau này.
- *Biến nào biết trước tương lai, biến nào không?* — Chỉ lịch (giờ/thứ/tháng) là known-future;
  19 biến đo chỉ dùng quá khứ. Đưa khí tượng tương lai thật vào là leakage.
- *Vì sao TFT hơn LSTM?* — Chọn biến, phân loại đầu vào, attention giải thích được,
  dự báo trực tiếp đa bước kèm quantile; LSTM không có các cơ chế này.
- *MAPE 12% có đạt không?* — Trình bày baseline persistence 32–47% và lập luận ở mục 5;
  cam kết báo cáo trung thực kèm sMAPE/MAE thay vì hứa trước.
- *VN_AQI dự báo tính thế nào khi chỉ dự báo 3 chất?* — Cận dưới từ 3 chất, nhưng PM2.5/O3
  đã là chất chính >99% số giờ trong lịch sử nên gần như trùng VN_AQI đầy đủ.
