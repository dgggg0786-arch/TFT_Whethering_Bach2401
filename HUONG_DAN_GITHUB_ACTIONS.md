# Đồng bộ mỗi giờ bằng GitHub Actions — hướng dẫn đưa lên GitHub

Bản này chạy thật: mỗi giờ GitHub Actions kéo dữ liệu Open-Meteo mới nhất
cho 5 thành phố, dựng encoder 168 giờ + decoder 72 giờ với biến
`fc_* previous_day3` đúng giao thức vòng 4, chạy checkpoint TFT v4 trên
CPU (không train lại), rồi commit `app/forecast.json` + `app/forecast.csv`.
App ưu tiên đọc `forecast.json` đồng bộ; không tải được hoặc mở offline
thì dùng snapshot nhúng mốc 24/12/2026 và ghi rõ trên banner. Báo cáo,
slide và mốc 24/12 trong tài liệu không đổi.

## Cấu trúc gói đưa lên repo

```
.github/workflows/hourly-forecast.yml   # cron mỗi giờ UTC + chạy tay
app/index.html                          # app (snapshot nhúng + đọc forecast.json)
app/forecast.json, app/forecast.csv     # forecast đồng bộ mới nhất
src/inference_hourly.py                 # pipeline inference theo giờ
src/common.py                           # VN_AQI + hằng số dùng chung
model/tft-v4-epoch=00-val_loss=27.3993.ckpt
requirements-inference.txt              # dependency tối thiểu
```

## Bước bạn tự làm (cần tài khoản GitHub của bạn)

1. Tạo repo **public** mới trên GitHub, ví dụ `tft-air-quality-hourly`
   (không tick thêm README/.gitignore mẫu để tránh xung đột).
2. Giải nén gói zip, mở terminal trong thư mục đã giải nén và push:

   ```bash
   git init -b main
   git add .
   git commit -m "TFT hourly forecast sync"
   git remote add origin https://github.com/<ten-cua-ban>/tft-air-quality-hourly.git
   git push -u origin main
   ```

   Hoặc kéo thả toàn bộ file/thư mục trong gói vào trang upload của repo
   (nhớ giữ đúng thư mục ẩn `.github`).
3. Vào repo → **Settings → Actions → General → Workflow permissions**,
   chọn **Read and write permissions** rồi Save (để workflow commit
   forecast mới).
4. Vào **Actions → Hourly TFT forecast → Run workflow** để chạy thử ngay,
   không chờ cron. Chạy xong sẽ có commit `forecast: hourly TFT sync ...`
   nếu mốc dữ liệu mới hơn bản trong repo.
5. Bật trang web: **Settings → Pages → Build and deployment → Source:
   Deploy from a branch → Branch: main / (root)** → Save. Sau vài phút
   app ở `https://<ten-cua-ban>.github.io/tft-air-quality-hourly/app/`
   và tự đọc `forecast.json` cùng thư mục mỗi lần mở.

## Vận hành và giới hạn

- Cron `7 * * * *` là phút 7 mỗi giờ **UTC**; GitHub Actions có thể trễ
  vài phút (đôi khi hơn) khi hệ thống bận, và lịch chạy có thể bị tắt
  nếu repo public không hoạt động lâu. Mốc dữ liệu thật luôn ghi trong
  `forecast.json` (`data_origin`) và trên banner app.
- Repo public: Actions miễn phí cho mục đích phi thương mại theo chính
  sách GitHub hiện hành; repo private bị tính phút Actions theo gói.
  Dữ liệu Open-Meteo bản miễn phí cũng dành cho phi thương mại, có giới
  hạn tần suất gọi — pipeline này gọi 15 request/giờ.
- Nếu mốc dữ liệu không đổi, script không ghi lại file và workflow không
  commit rác.
- Số "hiện tại" trên app là dữ liệu đầu vào Open-Meteo/CAMS tại mốc dữ
  liệu; đường 72 giờ là dự báo TFT. VN_AQI dự báo tính từ 3 chất
  PM2.5/PM10/O3 (cận dưới). Chatbot tra lịch sử theo ngày vẫn dùng dữ
  liệu nhúng tới 24/12/2026; phần hiện tại + dự báo 72 giờ đồng bộ mới.
- Checkpoint là file pickle của PyTorch: chỉ chạy checkpoint trong repo
  của chính bạn, không thay bằng file lạ.

## Chạy thử local

```bash
python -m venv .venv-inference
.venv-inference/bin/pip install --index-url https://download.pytorch.org/whl/cpu torch==2.5.1
.venv-inference/bin/pip install -r requirements-inference.txt
.venv-inference/bin/python src/inference_hourly.py --force
python -m http.server 8000 --directory app   # mở http://localhost:8000
```
