"""Train LSTM so sánh: encoder 168h + nhánh fc_* decoder, 3 seed ensemble.

Chạy: python src/train_lstm.py
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import (  # noqa: E402
    CITIES, FC_VARS, FEATURES, MAIN_CITIES, RESULTS, actuals_for, data_note,
    eval_starts, load_raw, log, mae_mean, metrics_from_preds, save_preds,
    split_positions, vn_aqi_eval,
)


def stage_lstm(seeds=(42, 123, 2026)):
    import torch
    import torch.nn as nn

    class LSTMForecaster(nn.Module):
        """Encoder LSTM 168h + nhánh fc decoder: mỗi mốc 72h nhận fc_* của mốc đó."""
        def __init__(self, n_enc, n_fc, hidden=128, layers=2, dropout=0.15):
            super().__init__()
            self.lstm = nn.LSTM(n_enc, hidden, num_layers=layers, batch_first=True,
                                dropout=dropout if layers > 1 else 0.0)
            self.fc_proj = nn.Sequential(nn.Linear(n_fc, 32), nn.ReLU(), nn.Dropout(dropout))
            self.head = nn.Sequential(nn.Dropout(dropout),
                                      nn.Linear(hidden + 32, 64), nn.ReLU(),
                                      nn.Linear(64, 3))

        def forward(self, x_enc, x_fc):
            out, _ = self.lstm(x_enc)
            h = out[:, -1].unsqueeze(1).expand(-1, 72, -1)
            z = torch.cat([h, self.fc_proj(x_fc)], dim=2)
            return self.head(z)

    config = dict(hidden=128, layers=2, dropout=0.15, lr=1e-3, weight_decay=1e-4,
                  batch_size=64, max_epochs=30, patience=5, train_stride=6,
                  seeds=list(seeds), cities=CITIES,
                  loss="L1(log1p standardized) + mean(|pred-a|/(a+10)) thang gốc",
                  note="encoder 168h + fc_* previous_day3 của 72h tương lai theo từng mốc, "
                       "3-seed ensemble, early stopping validation")
    df = load_raw()
    train_end, val_end, n = split_positions(df)
    train_mask = df.time_idx <= train_end
    mu, sd = df.loc[train_mask, FEATURES].mean(), df.loc[train_mask, FEATURES].std().replace(0, 1)
    fc_mu = df.loc[train_mask, FC_VARS].mean()
    fc_sd = df.loc[train_mask, FC_VARS].std().replace(0, 1)
    ylog_all = np.log1p(df[TARGETS].clip(lower=0))
    y_mu, y_sd = ylog_all[train_mask].mean(), ylog_all[train_mask].std()
    data = {}
    for ci, city in enumerate(CITIES):
        g = df[df.city == city].sort_values("time_idx")
        x = ((g[FEATURES] - mu) / sd).to_numpy(dtype=np.float32)
        onehot = np.zeros((len(g), len(CITIES)), dtype=np.float32); onehot[:, ci] = 1
        x = np.hstack([x, onehot])
        fc = ((g[FC_VARS] - fc_mu) / fc_sd).to_numpy(dtype=np.float32)
        ylog = ((np.log1p(g[TARGETS].clip(lower=0)) - y_mu) / y_sd).to_numpy(dtype=np.float32)
        data[city] = (x, fc, ylog)

    def make_windows(starts):
        xs, fcs, ys = [], [], []
        for city in CITIES:
            x, fc, ylog = data[city]
            for s in starts:
                xs.append(x[s - 168:s]); fcs.append(fc[s:s + 72]); ys.append(ylog[s:s + 72])
        return np.array(xs), np.array(fcs), np.array(ys)

    train_starts = list(range(168, train_end - 71, 6))
    x_tr, fc_tr, y_tr = make_windows(train_starts)
    val_starts = eval_starts(df, "validation", 24)
    x_val, fc_val, y_val = make_windows(val_starts)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    log("lstm4 device", device, "train windows", len(x_tr), "val windows", len(x_val),
        "data", json.dumps(data_note(df), ensure_ascii=False))
    y_mu_t = torch.tensor(y_mu.to_numpy(), dtype=torch.float32, device=device)
    y_sd_t = torch.tensor(y_sd.to_numpy(), dtype=torch.float32, device=device)

    def combined_loss(out, y):
        l1_log = torch.mean(torch.abs(out - y))
        pred_a = torch.clamp(torch.expm1(out * y_sd_t + y_mu_t), min=0)
        a = torch.expm1(y * y_sd_t + y_mu_t)
        return l1_log + torch.mean(torch.abs(pred_a - a) / (a + 10.0))

    tensors = [torch.from_numpy(a).to(device) for a in (x_tr, fc_tr, y_tr, x_val, fc_val, y_val)]
    x_tr_t, fc_tr_t, y_tr_t, x_val_t, fc_val_t, y_val_t = tensors

    def predict(model, split):
        starts = eval_starts(df, split, 6)
        xs, fcs, _ = make_windows(starts)
        cities = np.array([c for c in CITIES for _ in starts])
        starts_arr = np.array([s for c in CITIES for s in starts])
        outs = []
        with torch.no_grad():
            for i in range(0, len(xs), 128):
                outs.append(model(torch.from_numpy(xs[i:i + 128]).to(device),
                                  torch.from_numpy(fcs[i:i + 128]).to(device)).cpu().numpy())
        ylog_pred = np.concatenate(outs) * y_sd.to_numpy() + y_mu.to_numpy()
        return np.clip(np.expm1(ylog_pred), 0, None), cities, starts_arr

    per_seed, preds_by_split = [], {"validation": [], "test": []}
    cities_ref = starts_ref = None
    t0 = time.time()
    for seed in seeds:
        torch.manual_seed(seed); np.random.seed(seed)
        model = LSTMForecaster(x_tr.shape[2], len(FC_VARS), hidden=config["hidden"],
                               layers=config["layers"], dropout=config["dropout"]).to(device)
        opt = torch.optim.AdamW(model.parameters(), lr=config["lr"],
                                weight_decay=config["weight_decay"])
        sched = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, patience=2, factor=0.5)
        best_val, best_state, best_epoch, patience_left = np.inf, None, -1, config["patience"]
        history = []
        for epoch in range(config["max_epochs"]):
            model.train()
            perm = np.random.permutation(len(x_tr_t)); tot, nb = 0.0, 0
            for i in range(0, len(perm), config["batch_size"]):
                idx = torch.from_numpy(perm[i:i + config["batch_size"]]).to(device)
                opt.zero_grad()
                loss = combined_loss(model(x_tr_t[idx], fc_tr_t[idx]), y_tr_t[idx])
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step(); tot += float(loss) * len(idx); nb += len(idx)
            model.eval()
            with torch.no_grad():
                vtot = sum(float(combined_loss(model(x_val_t[i:i + 128], fc_val_t[i:i + 128]),
                                               y_val_t[i:i + 128])) * len(x_val_t[i:i + 128])
                           for i in range(0, len(x_val_t), 128))
                val_loss = vtot / len(x_val_t)
            sched.step(val_loss)
            history.append(dict(seed=seed, epoch=epoch, train_loss=tot / nb,
                                val_loss=val_loss, lr=opt.param_groups[0]["lr"]))
            log(f"lstm4 seed {seed} epoch {epoch} train {tot/nb:.4f} val {val_loss:.4f}")
            if val_loss < best_val - 1e-5:
                best_val, best_epoch, patience_left = val_loss, epoch, config["patience"]
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            else:
                patience_left -= 1
                if patience_left <= 0:
                    break
        model.load_state_dict(best_state); model.eval()
        ckpt = RESULTS / f"checkpoint_lstm_v4_seed{seed}.pt"
        torch.save(dict(state_dict=best_state, config=config, seed=seed,
                        best_epoch=best_epoch, best_val_loss=float(best_val)), ckpt)
        pd.DataFrame(history).to_csv(RESULTS / f"train_history_lstm_v4_seed{seed}.csv",
                                     index=False)
        per_seed.append(dict(seed=seed, best_epoch=best_epoch,
                             best_val_loss=float(best_val), epochs_run=len(history),
                             checkpoint=str(ckpt)))
        for split in ["validation", "test"]:
            preds, cities, starts_arr = predict(model, split)
            preds_by_split[split].append(preds)
            cities_ref, starts_ref = cities, starts_arr
        del model
        if device == "cuda":
            torch.cuda.empty_cache()

    all_m = []
    for split in ["validation", "test"]:
        preds = np.mean(preds_by_split[split], axis=0)
        actuals, cities_ref, starts_ref = actuals_for(df, split, 6)  # vá lỗi căn chỉnh chỉ số vòng 4
        save_preds("lstm_v4", split, preds, cities_ref, starts_ref)
        all_m.append(metrics_from_preds("lstm_v4", split, preds, actuals, cities_ref))
    metrics_df = pd.concat(all_m)
    metrics_df.to_csv(RESULTS / "metrics_lstm_v4.csv", index=False)
    summary = dict(model="lstm_v4", config=config, per_seed=per_seed,
                   train_seconds=time.time() - t0, data=data_note(df),
                   validation_mae_main_cities=mae_mean(metrics_df, "lstm_v4"),
                   validation_mae_all_cities=mae_mean(metrics_df, "lstm_v4", cities=CITIES),
                   train_windows=int(len(x_tr)), val_windows_earlystop=int(len(x_val)),
                   features=FEATURES + ["city_onehot_5"], fc_features=FC_VARS)
    (RESULTS / "train_summary_lstm_v4.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    log(json.dumps(summary, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    stage_lstm()
