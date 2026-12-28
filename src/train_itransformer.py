"""iTransformer so sánh (giao thức vòng 2, 2 thành phố).

Chạy: python src/train_itransformer.py
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import (  # noqa: E402
    CITIES_V2, RESULTS, TARGETS, TRAIN_END_POS, _train_neural_v2,
    actuals_for_v2, eval_starts_v2, load_raw_v2, log, metrics_from_preds_v2,
    save_preds_v2,
)


def stage_itransformer():
    import torch
    import torch.nn as nn

    class ITransformer(nn.Module):
        """Inverted Transformer: mỗi biến là một token (chuỗi 168h của biến đó),
        self-attention giữa các biến; RevIN theo cửa sổ; head riêng cho 3 biến target."""

        def __init__(self, n_vars, d_model=128, heads=4, layers=2, dropout=0.1):
            super().__init__()
            self.embed = nn.Linear(168, d_model)
            self.var_emb = nn.Embedding(n_vars, d_model)
            enc_layer = nn.TransformerEncoderLayer(d_model=d_model, nhead=heads,
                                                   dim_feedforward=256, dropout=dropout,
                                                   batch_first=True)
            self.encoder = nn.TransformerEncoder(enc_layer, num_layers=layers)
            self.head = nn.Linear(d_model, 72)
            self.n_vars = n_vars

        def forward(self, x):                    # x: (B,168,V)
            x = x.transpose(1, 2)                # (B,V,168)
            mu = x.mean(dim=2, keepdim=True)
            sd = x.std(dim=2, keepdim=True) + 1e-5
            xn = (x - mu) / sd
            tokens = self.embed(xn) + self.var_emb.weight.unsqueeze(0)
            enc = self.encoder(tokens)           # (B,V,d)
            out = self.head(enc[:, :3])          # 3 biến đầu là target
            out = out * sd[:, :3] + mu[:, :3]    # RevIN denorm (không gian log1p chuẩn hóa)
            return out.transpose(1, 2)           # (B,72,3)

    _train_neural_v2("itransformer", lambda nf: ITransformer(nf),
                  dict(d_model=128, heads=4, layers=2, dropout=0.1, lr=1e-3, batch_size=64,
                       max_epochs=20, patience=20, train_stride=6,
                       note="custom inverted Transformer, variable tokens, RevIN, log1p target"))


if __name__ == "__main__":
    stage_itransformer()
