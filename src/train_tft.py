"""Train TFT: Optuna tìm siêu tham số + TFT final (5 thành phố, fc_* vào decoder).

Chạy:
    python src/train_tft.py optuna [--trials 8]
    python src/train_tft.py final
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import (  # noqa: E402
    CITIES, CORE_VARS, FC_VARS, MAIN_CITIES, RESULTS, ROOT, SEED, TARGETS,
    TRAIN_END, VAL_END, V1_VALIDATION_MAE, actuals_for, aqi_level, build_model,
    data_note, eval_starts, forecast_vn_aqi, load_raw, log, mae_mean,
    metrics_from_preds, point_metrics, save_preds, split_positions, vn_aqi_eval,
)


def _tft_datasets():
    from pytorch_forecasting import TimeSeriesDataSet
    from pytorch_forecasting.data import GroupNormalizer, MultiNormalizer
    df = load_raw()
    for col in ["hour", "day_of_week", "month"]:
        df[col] = df[col].astype(str)
    train_end, val_end, _ = split_positions(df)
    training = TimeSeriesDataSet(
        df[df.time_idx <= train_end], time_idx="time_idx", target=TARGETS,
        group_ids=["city"], min_encoder_length=120, max_encoder_length=168,
        min_prediction_length=72, max_prediction_length=72,
        static_categoricals=["city"], static_reals=["latitude", "longitude"],
        time_varying_known_categoricals=["hour", "day_of_week", "month"],
        time_varying_known_reals=["time_idx", "hour_sin", "hour_cos", "dow_sin",
                                  "dow_cos", "is_weekend"] + FC_VARS,
        time_varying_unknown_reals=CORE_VARS,
        target_normalizer=MultiNormalizer([GroupNormalizer(groups=["city"]) for _ in TARGETS]),
        add_relative_time_idx=True, add_target_scales=True, add_encoder_length=True,
        allow_missing_timesteps=False)
    validation = TimeSeriesDataSet.from_dataset(
        training, df[df.time_idx <= val_end], min_prediction_idx=train_end + 1,
        stop_randomization=True)
    city_classes = [c for c, _ in sorted(
        training._categorical_encoders["__group_id__city"].classes_.items(),
        key=lambda kv: kv[1])]
    return df, training, validation, city_classes


def _tft_train(training, validation, hp, max_epochs, limit_train, limit_val,
                batch_size=64, checkpoint_dir=None, patience=3, seed=SEED):
    import lightning.pytorch as pl
    import torch
    from lightning.pytorch.callbacks import Callback, EarlyStopping, ModelCheckpoint
    hp = dict(hp)
    weight_decay = float(hp.pop("weight_decay", 0.0))
    torch.set_num_threads(2)
    pl.seed_everything(seed, workers=True)
    train_loader = training.to_dataloader(train=True, batch_size=batch_size, num_workers=2)
    val_loader = validation.to_dataloader(train=False, batch_size=64, num_workers=2,
                                          shuffle=False)
    model = build_model(training, log_interval=0, logging_metrics=[], **hp)
    n_params = sum(p.numel() for p in model.parameters())

    class TrackVal(Callback):
        def __init__(self):
            self.val_losses, self.train_losses = [], []

        def on_train_start(self, trainer, pl_module):
            if weight_decay > 0:
                for opt in trainer.optimizers:
                    for group in opt.param_groups:
                        group["weight_decay"] = weight_decay
                log(f"weight_decay={weight_decay} applied to optimizer")

        def on_validation_epoch_end(self, trainer, pl_module):
            v = trainer.callback_metrics.get("val_loss")
            if v is not None:
                self.val_losses.append(float(v))
            t = trainer.callback_metrics.get("train_loss_epoch")
            if t is not None:
                self.train_losses.append(float(t))
            import gc; gc.collect()
            log(f"epoch {len(self.val_losses)-1} val_loss="
                f"{self.val_losses[-1] if self.val_losses else float('nan'):.4f}")

    track = TrackVal()
    callbacks = [track, EarlyStopping(monitor="val_loss", patience=patience, mode="min")]
    ckpt_cb = None
    if checkpoint_dir is not None:
        ckpt_cb = ModelCheckpoint(dirpath=checkpoint_dir,
                                  filename="tft-v4-{epoch:02d}-{val_loss:.4f}",
                                  save_top_k=1, monitor="val_loss")
        callbacks.append(ckpt_cb)
    trainer = pl.Trainer(max_epochs=max_epochs, accelerator="auto", devices=1,
                         gradient_clip_val=0.1, limit_train_batches=limit_train,
                         limit_val_batches=limit_val, callbacks=callbacks, logger=False,
                         enable_progress_bar=False, log_every_n_steps=100)
    t0 = time.time()
    trainer.fit(model, train_dataloaders=train_loader, val_dataloaders=val_loader)
    return dict(model=model, trainer=trainer, n_params=n_params, seconds=time.time() - t0,
                val_losses=track.val_losses, train_losses=track.train_losses,
                best_val_loss=min(track.val_losses) if track.val_losses else float("nan"),
                best_epoch=int(np.argmin(track.val_losses)) if track.val_losses else -1,
                best_ckpt=ckpt_cb.best_model_path if ckpt_cb else None,
                epochs_run=len(track.val_losses))


def _tft_predict(model, dataset, city_classes, stride=6):
    from torch.utils.data import DataLoader, Sampler

    class ListSampler(Sampler):
        def __init__(self, indices):
            self.indices = indices

        def __iter__(self):
            return iter(self.indices)

        def __len__(self):
            return len(self.indices)

    idx = list(range(0, len(dataset), stride))
    try:
        loader = dataset.to_dataloader(train=False, batch_size=32, num_workers=0,
                                       sampler=ListSampler(idx))
    except TypeError:
        loader = DataLoader(dataset, batch_size=32, sampler=ListSampler(idx),
                            num_workers=0, collate_fn=dataset.collate_fn)
    raw = model.predict(loader, mode="raw", return_x=True)
    keep = (raw.x["decoder_lengths"].cpu().numpy() == 72) & \
           (raw.x["encoder_lengths"].cpu().numpy() == 168)
    quantiles = np.stack([np.sort(np.clip(raw.output.prediction[i].cpu().numpy(), 0, None),
                                  axis=2)[keep] for i in range(3)], axis=2)
    actuals = np.stack([raw.x["decoder_target"][i].cpu().numpy()[keep] for i in range(3)], axis=2)
    groups = raw.x["groups"].cpu().numpy().ravel()[keep]
    cities = np.array([city_classes[g] for g in groups])
    if "decoder_time_idx" in raw.x:
        starts = raw.x["decoder_time_idx"].cpu().numpy()[keep][:, 0]
    else:
        starts = raw.x["encoder_time_idx"].cpu().numpy()[keep][:, -1] + 1
    return quantiles, actuals, cities, starts, raw


def stage_optuna(n_trials=8):
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    df, training, validation, _ = _tft_datasets()
    log("data", json.dumps(data_note(df), ensure_ascii=False))
    del df
    trials = []

    def objective(trial):
        hp = dict(hidden_size=trial.suggest_categorical("hidden_size", [16, 32]),
                  attention_head_size=trial.suggest_categorical("attention_head_size", [2, 4]),
                  hidden_continuous_size=trial.suggest_categorical(
                      "hidden_continuous_size", [16, 32]),
                  dropout=trial.suggest_float("dropout", 0.15, 0.4),
                  learning_rate=trial.suggest_float("learning_rate", 3e-4, 3e-3, log=True),
                  weight_decay=trial.suggest_float("weight_decay", 1e-6, 1e-2, log=True),
                  lstm_layers=1)
        log(f"[optuna4 trial {trial.number}] {hp}")
        res = _tft_train(training, validation, hp, max_epochs=8, limit_train=200,
                          limit_val=100000, batch_size=64, patience=3)
        trials.append(dict(trial=trial.number, **hp, best_val_loss=res["best_val_loss"],
                           best_epoch=res["best_epoch"], epochs_run=res["epochs_run"],
                           val_losses=json.dumps([round(v, 4) for v in res["val_losses"]]),
                           n_params=res["n_params"], seconds=round(res["seconds"], 1)))
        pd.DataFrame(trials).to_csv(RESULTS / "optuna_trials_v4.csv", index=False)
        log(f"[optuna4 trial {trial.number}] best_val_loss={res['best_val_loss']:.4f} "
            f"epoch {res['best_epoch']}/{res['epochs_run']} ({res['seconds']:.0f}s)")
        return res["best_val_loss"]

    study = optuna.create_study(direction="minimize",
                                sampler=optuna.samplers.TPESampler(seed=SEED))
    study.optimize(objective, n_trials=n_trials)
    best = dict(study.best_params); best["lstm_layers"] = 1
    (RESULTS / "optuna_best_v4.json").write_text(
        json.dumps(dict(best_params=best, best_val_loss=study.best_value,
                        n_trials=n_trials,
                        trial_config="max 8 epochs, early stopping patience 3, "
                                     "200 train batches x64, full validation (5 cities), "
                                     "known-future calendar + fc_* previous_day3"),
                   ensure_ascii=False, indent=2), encoding="utf-8")
    log("OPTUNA4 BEST", best, study.best_value)


def _fetch_future_fc(city, lat, lon, start_ts, hours=72):
    """Lấy fc previous_day3 cho 72h sau mốc cuối dataset; lỗi mạng -> None."""
    import urllib.parse
    import urllib.request
    weather = ["temperature_2m", "relative_humidity_2m", "dew_point_2m",
               "surface_pressure", "cloud_cover", "wind_speed_10m",
               "wind_direction_10m", "wind_gusts_10m", "precipitation",
               "shortwave_radiation"]
    start = (start_ts + pd.Timedelta(hours=1)).date().isoformat()
    end = (start_ts + pd.Timedelta(hours=hours)).date().isoformat()
    params = {"latitude": lat, "longitude": lon,
              "hourly": ",".join(f"{v}_previous_day3" for v in weather),
              "start_date": start, "end_date": end, "timezone": "Asia/Ho_Chi_Minh"}
    url = "https://previous-runs-api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=60) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        h = payload["hourly"]
        out = pd.DataFrame({"timestamp": pd.to_datetime(h["time"])})
        for v in weather:
            out[f"fc_{v}"] = pd.to_numeric(pd.Series(h[f"{v}_previous_day3"]), errors="coerce")
        out["fc_wind_dir_sin"] = np.sin(np.deg2rad(out["fc_wind_direction_10m"]))
        out["fc_wind_dir_cos"] = np.cos(np.deg2rad(out["fc_wind_direction_10m"]))
        want = pd.date_range(start_ts + pd.Timedelta(hours=1), periods=hours, freq="h")
        out = out.set_index("timestamp").reindex(want)
        if out[FC_VARS].isna().any().any():
            return None
        return out[FC_VARS]
    except Exception as exc:
        log(f"future fc fetch failed {city}: {exc}")
        return None


def stage_final():
    from pytorch_forecasting import TemporalFusionTransformer, TimeSeriesDataSet
    best = json.loads((RESULTS / "optuna_best_v4.json").read_text(encoding="utf-8"))
    hp = best["best_params"]
    df, training, validation, city_classes = _tft_datasets()
    note_data = data_note(df)
    log("TFT v4 final hp:", hp, "data:", json.dumps(note_data, ensure_ascii=False))
    res = _tft_train(training, validation, hp, max_epochs=15, limit_train=100000,
                      limit_val=100000, batch_size=64,
                      checkpoint_dir=RESULTS / "checkpoints_v4", patience=3)
    log(f"TFT v4 trained {res['seconds']:.0f}s best_val={res['best_val_loss']:.4f} "
        f"best_epoch={res['best_epoch']} ckpt={res['best_ckpt']}")
    model = TemporalFusionTransformer.load_from_checkpoint(res["best_ckpt"])
    model.eval()
    _, val_end, _ = split_positions(df)
    test_ds = TimeSeriesDataSet.from_dataset(training, df, min_prediction_idx=val_end + 1,
                                             stop_randomization=True)
    all_m, all_q, raw_test = [], [], None
    for split, ds in [("validation", validation), ("test", test_ds)]:
        quantiles, actuals, cities, starts, raw = _tft_predict(model, ds, city_classes)
        if split == "test":
            raw_test = raw
        if split == "test":
            g0 = df[df.city == CITIES[0]].sort_values("time_idx")
            compare_end = int(g0.loc[g0.timestamp <= TEST_COMPARE_END, "time_idx"].max())
            keep = starts + 71 <= compare_end
            quantiles, actuals, cities, starts = quantiles[keep], actuals[keep], cities[keep], starts[keep]
        preds = quantiles[:, :, :, 1]
        save_preds("tft_v4", split, preds, cities, starts, quantiles=quantiles)
        all_m.append(metrics_from_preds("tft_v4", split, preds, actuals, cities))
        for ti, t in enumerate(TARGETS):
            for city in CITIES:
                m = cities == city
                for h in HORIZONS:
                    a = actuals[m, h - 1, ti]
                    row = dict(model="tft_v4", split=split, city=city, target=t,
                               horizon_h=int(h), n=int(m.sum()))
                    for qi, q in enumerate([0.1, 0.5, 0.9]):
                        diff = a - quantiles[m, h - 1, ti, qi]
                        row[f"pinball_q{int(q*100)}"] = np.maximum(q * diff, (q - 1) * diff).mean()
                    row["coverage_10_90_pct"] = np.mean(
                        (a >= quantiles[m, h - 1, ti, 0]) & (a <= quantiles[m, h - 1, ti, 2])) * 100
                    row["interval_width_mean"] = np.mean(quantiles[m, h - 1, ti, 2]
                                                         - quantiles[m, h - 1, ti, 0])
                    all_q.append(row)
        log(split, len(cities), "windows")
    metrics_df = pd.concat(all_m)
    metrics_df.to_csv(RESULTS / "metrics_tft_v4.csv", index=False)
    pd.DataFrame(all_q).to_csv(RESULTS / "quantile_metrics_tft_v4.csv", index=False)

    hist = pd.DataFrame(dict(epoch=range(len(res["val_losses"])), val_loss=res["val_losses"],
                             train_loss=(res["train_losses"]
                                         + [np.nan] * len(res["val_losses"]))[:len(res["val_losses"])]))
    hist.to_csv(RESULTS / "train_history_tft_v4_by_epoch.csv", index=False)
    hist.to_csv(RESULTS / "train_history_tft_v4.csv", index=False)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(8, 4.5))
        ax.plot(hist["epoch"], hist["train_loss"], marker="o", label="train loss")
        ax.plot(hist["epoch"], hist["val_loss"], marker="s", label="val loss")
        ax.axvline(res["best_epoch"], color="gray", linestyle="--", label="best epoch")
        ax.set_xlabel("epoch"); ax.set_ylabel("quantile loss (sum 3 targets)")
        ax.legend(); ax.grid(alpha=.3)
        ax.set_title("TFT v4 (5 cities + fc decoder) training history")
        fig.tight_layout(); fig.savefig(RESULTS / "train_history_tft_v4.png", dpi=150)
    except Exception as exc:
        log("plot failed", exc)

    note = ""
    try:
        interp = model.interpret_output(raw_test.output, reduction="mean")
        for key in ["encoder_variables", "decoder_variables", "static_variables"]:
            if key in interp:
                vals = interp[key].cpu().numpy().ravel()
                var_names = getattr(model, f"{key[:-len('_variables')]}_variables", None)
                if var_names is None or len(var_names) != len(vals):
                    var_names = [f"{key}_{i}" for i in range(len(vals))]
                imp = pd.DataFrame({"variable": list(var_names), "importance": vals})
                imp["importance_share_pct"] = imp["importance"] / imp["importance"].sum() * 100
                imp.sort_values("importance", ascending=False).to_csv(
                    RESULTS / f"variable_importance_{key}_v4.csv", index=False)
        if "attention" in interp:
            att = interp["attention"].cpu().numpy()
            np.save(RESULTS / "attention_mean_v4.npy", att)
            note = (f"attention shape={att.shape}; top encoder positions: "
                    f"{np.argsort(att.mean(axis=tuple(range(att.ndim - 1))))[::-1][:10].tolist()}")
    except Exception as exc:
        note = f"interpret_output failed: {type(exc).__name__}: {exc}"
    log(note)

    # forecast 72h: fc tương lai lấy previous_day3 thật nếu API có, không thì persistence fc cuối
    future_rows, fc_source = [], {}
    for city, g in df.groupby("city"):
        g = g.sort_values("time_idx")
        last = g.iloc[-1]
        fc_future = _fetch_future_fc(city, float(last["latitude"]), float(last["longitude"]),
                                     pd.Timestamp(last["timestamp"]))
        fc_source[city] = "previous_day3_api" if fc_future is not None else "persistence_last_fc"
        for step in range(1, 73):
            ts = pd.Timestamp(last["timestamp"]) + pd.Timedelta(hours=step)
            row = last.copy()
            row["timestamp"] = ts
            row["time_idx"] = int(last["time_idx"]) + step
            row["hour"] = str(ts.hour); row["day_of_week"] = str(ts.dayofweek)
            row["month"] = str(ts.month)
            row["is_weekend"] = int(ts.dayofweek >= 5)
            row["hour_sin"] = np.sin(2 * np.pi * ts.hour / 24)
            row["hour_cos"] = np.cos(2 * np.pi * ts.hour / 24)
            row["dow_sin"] = np.sin(2 * np.pi * ts.dayofweek / 7)
            row["dow_cos"] = np.cos(2 * np.pi * ts.dayofweek / 7)
            if fc_future is not None:
                for v in FC_VARS:
                    row[v] = float(fc_future.iloc[step - 1][v])
            future_rows.append(row)
    future_df = pd.concat([df, pd.DataFrame(future_rows)], ignore_index=True)
    predict_ds = TimeSeriesDataSet.from_dataset(training, future_df, predict=True,
                                                stop_randomization=True)
    loader = predict_ds.to_dataloader(train=False, batch_size=2, num_workers=0)
    raw_f = model.predict(loader, mode="raw", return_x=True)
    f_cities = [city_classes[g] for g in raw_f.x["groups"].cpu().numpy().ravel()]
    f_preds = {t: np.sort(np.clip(raw_f.output.prediction[i].cpu().numpy(), 0, None), axis=2)
               for i, t in enumerate(TARGETS)}
    records = []
    for i, city in enumerate(f_cities):
        g = df[df.city == city].sort_values("timestamp")
        last_ts = g["timestamp"].max()
        history = {"pm2_5": g["pm2_5"].to_numpy()[-11:], "pm10": g["pm10"].to_numpy()[-11:]}
        aqi_pred, dominant = forecast_vn_aqi({t: f_preds[t][i, :, 1] for t in TARGETS}, history)
        levels = aqi_level(aqi_pred).astype(str)
        for step in range(72):
            rec = dict(city=city, timestamp=str(last_ts + pd.Timedelta(hours=step + 1)),
                       horizon_h=step + 1, vn_aqi_pred=float(aqi_pred[step]),
                       vn_aqi_level=levels[step], dominant_pollutant=dominant[step])
            for t in TARGETS:
                rec[f"{t}_q10"] = float(f_preds[t][i, step, 0])
                rec[f"{t}_q50"] = float(f_preds[t][i, step, 1])
                rec[f"{t}_q90"] = float(f_preds[t][i, step, 2])
            records.append(rec)
    fdf = pd.DataFrame(records).sort_values(["city", "horizon_h"])
    fdf.to_csv(RESULTS / "forecast_next_72h_v4.csv", index=False)
    fdf.to_json(RESULTS / "forecast_next_72h_v4.json", orient="records",
                force_ascii=False, indent=1)

    summary = dict(model="tft_v4", hp=hp, optuna_best_val_loss_trial=best["best_val_loss"],
                   n_params=res["n_params"], train_seconds=res["seconds"],
                   best_val_loss=res["best_val_loss"], best_epoch=res["best_epoch"],
                   val_losses=res["val_losses"], epochs_run=res["epochs_run"],
                   checkpoint=res["best_ckpt"], data=note_data, fc_future_source=fc_source,
                   validation_mae_main_cities=mae_mean(metrics_df, "tft_v4"),
                   validation_mae_all_cities=mae_mean(metrics_df, "tft_v4", cities=CITIES),
                   config=dict(max_epochs=15, limit_train_batches="full",
                               limit_val_batches="full", batch_size=64,
                               early_stopping="patience_3", seed=SEED,
                               known_future="calendar + fc_* previous_day3"),
                   importance_note=note)
    (RESULTS / "train_summary_tft_v4.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    log(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train TFT (Optuna + final)")
    parser.add_argument("stage", choices=["optuna", "final"])
    parser.add_argument("--trials", type=int, default=8)
    args = parser.parse_args()
    stage_optuna(args.trials) if args.stage == "optuna" else stage_final()
