# Hướng đáp ứng hai yêu cầu kỹ thuật: MAPE ≤12% (24h) và MAE PM2.5 ≤15 µg/m³

Ngày phân tích: 2026-12-24. Dữ liệu: test từ 2026-01-01, gốc dự báo cách 6 giờ, kết quả vòng 2.

## Kết luận ngắn

- **MAE PM2.5 ≤15 ở mốc 24h: đạt được.** TP.HCM đã đạt ở mọi model (7,89–10,51). Hà Nội model tốt nhất hiện tại là LSTM 16,62; cần cải thiện khoảng 10%. Thử nghiệm oracle cho thấy thêm thời tiết tương lai kéo một mô hình tuyến tính đơn giản từ 16,77 xuống 15,22 ở Hà Nội, nên LSTM/TFT chống overfit + dự báo thời tiết tương lai + ensemble có cơ hội thực tế chạm ≤15.
- **MAPE ≤12% ở mốc 24h từng giờ: không đạt được một cách trung thực với dữ liệu/bài toán hiện tại.** Model tốt nhất hiện tại: Hà Nội 39,53% (LSTM), TP.HCM 27,59% (iTransformer). Ngay cả khi "ăn gian" cho model biết trước toàn bộ thời tiết và chất ô nhiễm tương lai kể cả PM10 tại đúng giờ đích (oracle, không dùng được thật), MAPE Hà Nội vẫn 17,80%. Muốn MAPE 12% ở Hà Nội cần MAE khoảng 5–6 µg/m³ tại mốc 24h, trong khi riêng biến động 1 giờ của PM2.5 đã có MAE persistence 4,84.

## Bằng chứng số liệu

### MAPE theo các định nghĩa đánh giá khác nhau (PM2.5, test)

| Định nghĩa | Hà Nội tốt nhất | TP.HCM tốt nhất |
|---|---|---|
| Từng giờ tại mốc 24h | 39,53% (LSTM) | 27,59% (iTransformer) |
| WAPE tại mốc 24h | 36,48% (LSTM) | 28,36% (iTransformer) |
| Trung bình ngày 0–24h | 24,56% (LSTM) | 17,45% (iTransformer) |
| Trung bình 72h | 26,06% (LSTM) | 20,46% (LSTM) |
| Chỉ giờ PM2.5 thực ≥25 | 28,53% (LSTM) | 25,02% (TFT v2) |
| MAPE của VN_AQI tại 24h | 40,82% (TFT v2) | 31,94% (TFT v2) |

Không định nghĩa hợp lệ nào trong các định nghĩa trên xuống được 12%.

### Giới hạn nội tại của chuỗi

Persistence trên test: mốc 1h MAPE 10,59% (Hà Nội) / 9,82% (TP.HCM); mốc 3h đã 28,19% / 23,28%; mốc 24h 46,57% / 31,61%. Tương quan PM2.5 cách nhau 24h chỉ 0,60 (Hà Nội) và 0,64 (TP.HCM).

### Thử nghiệm oracle (giới hạn trên của thông tin)

Hồi quy Ridge dự báo PM2.5 tại t+24, train ≤2025-06-30, test từ 2026-01-01:

| Thông tin đầu vào | Hà Nội MAE / MAPE | TP.HCM MAE / MAPE |
|---|---|---|
| Chỉ quá khứ PM2.5 | 16,77 / 46,82% | 7,54 / 29,11% |
| + thời tiết tương lai tại giờ đích | 15,22 / 39,25% | 6,98 / 26,49% |
| + chất ô nhiễm tương lai (trừ PM10) | 10,38 / 27,39% | 5,44 / 20,65% |
| + toàn bộ tương lai kể cả PM10 | 8,37 / 17,80% | 3,47 / 11,33% |

Kể cả oracle toàn phần vẫn không đạt MAPE 12% ở Hà Nội. Đây là bằng chứng mạnh nhất rằng chỉ tiêu MAPE 12% tại mốc 24h từng giờ vượt quá giới hạn thông tin của bài toán.

### Tài liệu ngoài

Nghiên cứu RF-LSTM dự báo PM2.5 theo mốc cho MAPE 9,3% ở 1h nhưng tăng tới 48,2% ở 24h. Nghiên cứu LSTM Mexico City tại mốc 24h cho MAPE trung bình khoảng 67–79% tùy trạm. Mức MAPE 12% trong văn liệu thường gắn với mốc 1 giờ, không phải 24 giờ.

## Ba hướng xử lý

### Hướng A — Giữ nguyên định nghĩa, tối đa hóa khả năng đạt MAE và báo cáo MAPE trung thực

Train vòng 3 chống overfit (early stopping, lr thấp, dropout cao, Optuna nhiều trial), thêm dự báo thời tiết tương lai làm known-future input, thêm thành phố vào train, ensemble LSTM+TFT. Mục tiêu: MAE Hà Nội ≤15, MAPE giảm tối đa nhưng dự kiến vẫn khoảng 30–40% ở Hà Nội. Trong báo cáo trình bày phân tích giới hạn nội tại ở trên để giải thích chỉ tiêu MAPE.

### Hướng B — Thương lượng lại định nghĩa chỉ tiêu MAPE với giảng viên

Đề xuất thay "MAPE ≤12% tại 24h" bằng một trong các chỉ tiêu đo được và có ý nghĩa vận hành: WAPE, sMAPE, MAPE trung bình ngày, hoặc độ chính xác mức VN_AQI + recall cảnh báo. Kèm bằng chứng oracle và văn liệu cho thấy 12% từng giờ tại 24h không khả thi. Đây là hướng duy nhất để "đáp ứng cả hai yêu cầu" trên giấy tờ mà không gian lận số liệu.

### Hướng C — Sản phẩm hai tầng

Tầng nowcast 1 giờ: MAPE khoảng 10% (persistence đã đạt 10,59%/9,82%; model chuyên dụng cho mốc 1h sẽ tốt hơn). Tầng dự báo 24–72h: đạt MAE PM2.5 ≤15 tại TP.HCM và tiến tới tại Hà Nội. Hai chỉ tiêu được đáp ứng ở hai tầng khác nhau, ghi rõ phạm vi, không trộn lẫn.

## Khuyến nghị

Kết hợp A + B: train vòng 3 để chạm MAE ≤15 ở cả hai thành phố, đồng thời đưa phân tích giới hạn MAPE vào báo cáo và đề xuất định nghĩa chỉ tiêu thay thế. Không chọn subset đẹp, không dùng dữ liệu tương lai quan trắc, không sửa công thức MAPE để ép đạt 12%.
