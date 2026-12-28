"""Báo cáo thống kê vòng 4: so sánh model, VN_AQI, chỉ tiêu, quyết định app.

Chạy: python src/report.py   (cần metrics/preds TFT + LSTM trong results/)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import (  # noqa: E402
    CITIES, HORIZONS, MAIN_CITIES, RESULTS, V1_VALIDATION_MAE, data_note, load_preds,
    load_raw, log, mae_mean, md_table, vn_aqi_eval,
)


def stage_report():
    df = load_raw()
    frames = []
    for name in ["tft_v4", "lstm_v4"]:
        p = RESULTS / f"metrics_{name}.csv"
        if p.exists():
            frames.append(pd.read_csv(p))
        else:
            log(f"THIẾU {p.name} — bỏ qua {name}")
    v4 = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    prev_frames = []
    for fname in ["comparison_all_models_v3.csv", "comparison_all_models_v2.csv"]:
        p = RESULTS / fname
        if p.exists():
            prev = pd.read_csv(p)
            prev["horizon_h"] = pd.to_numeric(prev["horizon_h"], errors="coerce")
            prev = prev[prev.horizon_h.isin(HORIZONS)].copy()
            prev["horizon_h"] = prev["horizon_h"].astype(int)
            prev_frames.append(prev)
            log(f"đọc {fname}: {len(prev)} dòng so sánh vòng trước")
            break
    if not prev_frames:
        log("THIẾU comparison_all_models_v3/v2.csv — không so được vòng trước")
    prev = prev_frames[0] if prev_frames else None
    # vòng trước chỉ có Hà Nội+TP.HCM; bảng chính so trên 2 thành phố này
    all_main = pd.concat([x for x in [v4[v4.city.isin(MAIN_CITIES)] if len(v4) else v4, prev]
                          if x is not None and len(x)], ignore_index=True)
    all_main.to_csv(RESULTS / "comparison_main_cities_v4.csv", index=False)
    if len(v4):
        v4.to_csv(RESULTS / "comparison_all_models_v4.csv", index=False)

    def rank(frame, split):
        sub = frame[frame.split == split]
        return (sub.groupby("model")
                .agg(MAE_mean=("MAE", "mean"), RMSE_mean=("RMSE", "mean"),
                     MAPE_mean=("MAPE_pct", "mean"), sMAPE_mean=("sMAPE_pct", "mean"))
                .reset_index().sort_values("MAE_mean"))

    aqi_frames = []
    for name in ["tft_v4", "lstm_v4"]:
        try:
            z = load_preds(name, "test")
            aqi_frames.append(vn_aqi_eval(df, name, z["preds"], z["cities"], z["starts"]))
        except FileNotFoundError:
            log(f"THIẾU preds {name} test — bỏ qua VN_AQI")
    aqi_all = pd.concat(aqi_frames, ignore_index=True) if aqi_frames else pd.DataFrame()
    if len(aqi_all):
        aqi_all.to_csv(RESULTS / "vn_aqi_all_models_v4.csv", index=False)

    v4_val = {m: mae_mean(v4, m) for m in ["tft_v4", "lstm_v4"]
              if len(v4) and m in set(v4.model)}
    best_v4 = min(v4_val, key=v4_val.get) if v4_val else None
    decision = dict(tft_v1_validation_mae_mean_main_cities=V1_VALIDATION_MAE,
                    v4_validation_mae_mean_main_cities=v4_val, best_v4_model=best_v4,
                    beats_v1_on_validation=bool(best_v4 and v4_val[best_v4] < V1_VALIDATION_MAE),
                    forecast_replaced=False, data=data_note(df),
                    note="Không tự ý thay file forecast app. Nếu TFT v4 thắng validation "
                         "Hà Nội+TP.HCM so với mốc v1 17,700 thì dùng forecast_next_72h_v4.json "
                         "(5 thành phố, fc previous_day3) sau khi kiểm chứng; nếu LSTM v4 "
                         "thắng cần sinh forecast app từ LSTM v4.")
    (RESULTS / "forecast_replacement_decision_v4.json").write_text(
        json.dumps(decision, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = ["# Thống kê vòng 4 — 5 thành phố lớn + dự báo thời tiết vào decoder\n",
             "Người dùng chốt: đưa dự báo thời tiết tương lai vào decoder, thêm đủ 5 thành phố "
             "lớn (Hà Nội, TP.HCM, Đà Nẵng, Hải Phòng, Cần Thơ), dữ liệu lấy từ 2024-01-01. "
             f"Khoảng chung hiệu dụng {df.timestamp.min()} đến {df.timestamp.max()} "
             "(archive previous runs thiếu giờ đầu tháng 1/2024). Nguồn duy nhất Open-Meteo; "
             "known-future = lịch + fc_* previous_day3 (phát hành 72h trước giờ đích, "
             "không leakage); quan trắc tương lai thật không vào decoder. Split giữ nguyên: "
             "train ≤2025-06-30, validation 2025-07-01..2025-12-31, test từ 2026-01-01; "
             "encoder 168h, decoder 72h, gốc cách 6 giờ; test so sánh giữ khoảng cũ đến "
             "2026-12-09 dù dữ liệu kéo dài tới tháng 12/2026 muộn nhất đủ dữ liệu "
             "(phần mới nhất dùng cho forecast app); chọn model bằng validation "
             "Hà Nội+TP.HCM. Lưu ý train vòng 4 ngắn hơn vòng 1-3 (từ 2024 thay vì 2023) "
             "nên so sánh validation/test cùng mốc nhưng lượng dữ liệu train khác nhau.\n"]
    for name in ["tft_v4", "lstm_v4"]:
        p = RESULTS / f"train_summary_{name}.json"
        if p.exists():
            lines.append(f"## Cấu hình {name}\n```json\n{p.read_text(encoding='utf-8')[:3000]}\n```\n")
    opt = RESULTS / "optuna_trials_v4.csv"
    if opt.exists():
        t = pd.read_csv(opt)
        lines.append("## Optuna vòng 4 (TFT)\n8 trial, max 8 epoch, early stopping patience 3, "
                     "200 train batch ×64, full validation 5 thành phố.\n"
                     + md_table(t, list(t.columns),
                                 {"best_val_loss": "{:.4f}", "dropout": "{:.3f}",
                                  "learning_rate": "{:.5f}", "weight_decay": "{:.2e}",
                                  "seconds": "{:.0f}"}) + "\n")
    if prev is None:
        lines.append("**Thiếu file so sánh vòng trước nên bảng chính chỉ có vòng 4.**\n")
    lines.append("## Xếp hạng chính — Hà Nội + TP.HCM (so vòng trước)\n")
    lines.append("### Validation (căn cứ chọn model)\n" + md_table(rank(all_main, "validation"),
                 ["model", "MAE_mean", "RMSE_mean", "MAPE_mean", "sMAPE_mean"]) + "\n")
    lines.append("### Test\n" + md_table(rank(all_main, "test"),
                 ["model", "MAE_mean", "RMSE_mean", "MAPE_mean", "sMAPE_mean"]) + "\n")
    if len(v4):
        lines.append("## Xếp hạng vòng 4 — đủ 5 thành phố\n")
        lines.append("### Validation\n" + md_table(rank(v4, "validation"),
                     ["model", "MAE_mean", "RMSE_mean", "MAPE_mean", "sMAPE_mean"]) + "\n")
        lines.append("### Test\n" + md_table(rank(v4, "test"),
                     ["model", "MAE_mean", "RMSE_mean", "MAPE_mean", "sMAPE_mean"]) + "\n")
        test4 = v4[v4.split == "test"].sort_values(["city", "target", "horizon_h", "model"])
        lines.append("## Metric test vòng 4 chi tiết (5 thành phố)\n" + md_table(test4,
                     ["model", "city", "target", "horizon_h", "n", "MAE", "RMSE",
                      "MAPE_pct", "sMAPE_pct", "bias"]) + "\n")
    if len(aqi_all):
        lines.append("## VN_AQI test vòng 4\n"
                     + md_table(aqi_all[aqi_all.city.isin(["ALL_MAIN", "ALL"])],
                                 ["model", "city", "n", "level_accuracy_pct", "aqi_mae",
                                  "aqi_bias", "alert101_precision_pct", "alert101_recall_pct",
                                  "alert151_precision_pct", "alert151_recall_pct"]) + "\n"
                     "ALL_MAIN = Hà Nội+TP.HCM (so vòng trước), ALL = 5 thành phố. "
                     "VN_AQI dự báo chỉ từ PM2.5/PM10/O3 nên là cận dưới của VN_AQI đủ 6 chất.\n")
    qpath = RESULTS / "quantile_metrics_tft_v4.csv"
    if qpath.exists():
        q = pd.read_csv(qpath)
        lines.append("## Quantile TFT v4 (test)\n" + md_table(q[q.split == "test"],
                     ["city", "target", "horizon_h", "n", "pinball_q10", "pinball_q50",
                      "pinball_q90", "coverage_10_90_pct", "interval_width_mean"]) + "\n")
    for key in ["encoder_variables", "decoder_variables", "static_variables"]:
        p = RESULTS / f"variable_importance_{key}_v4.csv"
        if p.exists():
            lines.append(f"## Variable importance TFT v4 — {key} (top 15)\n"
                         + md_table(pd.read_csv(p).head(15),
                                     ["variable", "importance", "importance_share_pct"]) + "\n")
    chk = all_main[(all_main.split == "test") & (all_main.target == "pm2_5")
                   & (all_main.horizon_h == 24)].copy()
    chk["MAE_le_15"] = np.where(chk["MAE"] <= 15, "ĐẠT", "chưa đạt")
    chk["MAPE_le_12"] = np.where(chk["MAPE_pct"] <= 12, "ĐẠT", "chưa đạt")
    lines.append("## Kiểm tra chỉ tiêu PM2.5 mốc 24h trên test (Hà Nội + TP.HCM)\n"
                 + md_table(chk.sort_values(["city", "MAE"]),
                             ["model", "city", "MAE", "MAE_le_15", "MAPE_pct", "MAPE_le_12"])
                 + "\n")
    if len(v4):
        chk5 = v4[(v4.split == "test") & (v4.target == "pm2_5") & (v4.horizon_h == 24)].copy()
        chk5["MAE_le_15"] = np.where(chk5["MAE"] <= 15, "ĐẠT", "chưa đạt")
        chk5["MAPE_le_12"] = np.where(chk5["MAPE_pct"] <= 12, "ĐẠT", "chưa đạt")
        lines.append("## Chỉ tiêu PM2.5 24h vòng 4 — đủ 5 thành phố\n"
                     + md_table(chk5.sort_values(["city", "MAE"]),
                                 ["model", "city", "MAE", "MAE_le_15", "MAPE_pct", "MAPE_le_12"])
                     + "\n")
    lines.append("## Quyết định forecast cho app\n"
                 f"- Validation MAE Hà Nội+TP.HCM: TFT v1 {V1_VALIDATION_MAE:.3f}; vòng 4: "
                 + ", ".join(f"{m} {v:.3f}" for m, v in v4_val.items()) + ".\n"
                 f"- Model vòng 4 tốt nhất: {best_v4}; "
                 f"{'THẮNG' if decision['beats_v1_on_validation'] else 'chưa thắng'} mốc v1.\n"
                 "- Không tự ý thay file forecast app trong stage này; quyết định sau kiểm chứng. "
                 "Forecast v4 tính từ mốc cuối dataset lịch sử, không phải thời gian thực.\n")
    lines.append("## Giới hạn\n"
                 "- Dữ liệu lưới mô hình Open-Meteo/CAMS/ERA5 đại diện cấp thành phố, không phải "
                 "trạm đo, không dự báo theo quận/huyện.\n"
                 "- fc_* là dự báo previous_day3 (phát hành 72h trước giờ đích): đúng thông tin "
                 "có tại gốc dự báo nhưng kém chính xác hơn dự báo phát hành sát giờ đích; "
                 "vận hành thật có thể dùng bản dự báo mới nhất cho từng mốc.\n"
                 "- Train từ 2024 nên ngắn hơn vòng 1-3; đổi lại mọi mẫu đủ fc_* và 5 chuỗi "
                 "thành phố giúp static/embedding học tốt hơn.\n"
                 "- MAPE từng giờ cao một phần vì nồng độ có giờ gần 0; đọc kèm MAE/RMSE/sMAPE.\n")
    (RESULTS / "THONG_KE_VONG4.md").write_text("\n".join(lines), encoding="utf-8")
    log("report4 written", RESULTS / "THONG_KE_VONG4.md")
    log("decision", json.dumps(decision, ensure_ascii=False))


if __name__ == "__main__":
    stage_report()
