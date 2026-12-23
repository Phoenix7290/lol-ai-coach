"""Train minute-by-minute Win Probability classifier (LightGBM -> ONNX).

Contract: ml/contract.json -> models.winprob
  Input:   `features` float32 [batch, 16]
  Outputs: `label` int64 [batch], `probabilities` float32 [batch, 2]

Usage:
  python3 -m ml.train_winprob --data-dir data --out ml/artifacts/winprob.onnx
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

from ml.features import (
    CONTRACT,
    WINPROB_FEATURES,
    baseline_winprob_score,
    build_winprob_dataset,
    load_cached_matches,
    make_synthetic_match_pair,
)


def _match_level_split(
    X: np.ndarray,
    y: np.ndarray,
    metas: List[Dict[str, object]],
    val_ratio: float = 0.25,
    seed: int = 42,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Split strictly by match_id to avoid minute-snapshot data leakage."""
    match_ids = sorted({str(m["match_id"]) for m in metas})
    if len(match_ids) < 2:
        idx = np.arange(len(y))
        return X[idx], y[idx], X[idx], y[idx]

    rng = np.random.default_rng(seed)
    rng.shuffle(match_ids)
    n_val = max(1, int(round(len(match_ids) * val_ratio)))
    val_ids = set(match_ids[:n_val])

    train_idx = [i for i, m in enumerate(metas) if str(m["match_id"]) not in val_ids]
    val_idx = [i for i, m in enumerate(metas) if str(m["match_id"]) in val_ids]
    return X[train_idx], y[train_idx], X[val_idx], y[val_idx]


def _brier_score(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    return float(np.mean((y_true.astype(np.float32) - y_prob.astype(np.float32)) ** 2))


def _log_loss(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    p = np.clip(y_prob.astype(np.float64), 1e-6, 1.0 - 1e-6)
    yt = y_true.astype(np.float64)
    return float(-np.mean(yt * np.log(p) + (1.0 - yt) * np.log(1.0 - p)))


def train_and_export(data_dir: Path, out_path: Path, allow_synthetic: bool = True) -> int:
    pairs = load_cached_matches(data_dir)
    if not pairs:
        if not allow_synthetic:
            print(f"[winprob] No cached BR1_* matches found in {data_dir}.", file=sys.stderr)
            return 1
        print(f"[winprob] No cached BR1_* matches in {data_dir}; using synthetic fixture.")
        pairs = [make_synthetic_match_pair()]

    X, y, metas = build_winprob_dataset(pairs)
    X_tr, y_tr, X_val, y_val = _match_level_split(X, y, metas)

    base_p = baseline_winprob_score(X_val)
    print(
        f"[winprob] Loaded {len(pairs)} matches | rows={len(X)} (train={len(X_tr)}, val={len(X_val)}) "
        f"| features={len(WINPROB_FEATURES)}"
    )
    print(
        f"[winprob] Baseline sigmoid | val_brier={_brier_score(y_val, base_p):.4f} "
        f"| val_logloss={_log_loss(y_val, base_p):.4f} "
        f"| val_acc={float(np.mean((base_p >= 0.5) == y_val)):.4f}"
    )

    try:
        import lightgbm as lgb
        import onnxmltools
        from onnxmltools.convert.common.data_types import FloatTensorType
    except ImportError as exc:
        print(
            f"[winprob] Optional training/export dependency missing ({exc}).\n"
            "          Install with: uv pip install -r ml/requirements.txt\n"
            "          Or run ml/notebooks/01_train_winprob_onnx.ipynb in Google Colab.\n"
            "          Graceful fallback: validated feature pipeline and baseline scorer only.",
            file=sys.stderr,
        )
        return 0

    spec = CONTRACT["models"]["winprob"]
    opset = int(spec["opset_version"])
    n_features = len(WINPROB_FEATURES)

    model = lgb.LGBMClassifier(
        objective="binary",
        n_estimators=220,
        learning_rate=0.04,
        num_leaves=15,
        min_child_samples=20,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        verbose=-1,
    )
    model.fit(X_tr, y_tr)

    val_prob = model.predict_proba(X_val)[:, 1]
    print(
        f"[winprob] LightGBM | val_brier={_brier_score(y_val, val_prob):.4f} "
        f"| val_logloss={_log_loss(y_val, val_prob):.4f} "
        f"| val_acc={float(np.mean((val_prob >= 0.5) == y_val)):.4f}"
    )

    onnx_model = onnxmltools.convert_lightgbm(
        model,
        initial_types=[(spec["input"]["name"], FloatTensorType([None, n_features]))],
        target_opset=opset,
        zipmap=False,
    )

    # Ensure output tensor names match ml/contract.json exactly.
    out_names = [o["name"] for o in spec["outputs"]]
    if len(onnx_model.graph.output) >= 2:
        old_label = onnx_model.graph.output[0].name
        old_probs = onnx_model.graph.output[1].name
        rename = {old_label: out_names[0], old_probs: out_names[1]}
        for node in onnx_model.graph.node:
            for i, out_n in enumerate(node.output):
                if out_n in rename:
                    node.output[i] = rename[out_n]
        onnx_model.graph.output[0].name = out_names[0]
        onnx_model.graph.output[1].name = out_names[1]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    onnxmltools.utils.save_model(onnx_model, str(out_path))

    meta_out = out_path.with_suffix(".meta.json")
    meta_out.write_text(
        json.dumps(
            {
                "artifact": str(out_path.name),
                "schema_version": CONTRACT["schema_version"],
                "input_name": spec["input"]["name"],
                "input_shape": spec["input"]["shape"],
                "outputs": out_names,
                "features": WINPROB_FEATURES,
                "num_matches": len(pairs),
                "num_rows": int(len(X)),
                "val_brier": round(_brier_score(y_val, val_prob), 5),
                "val_logloss": round(_log_loss(y_val, val_prob), 5),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[winprob] Exported ONNX -> {out_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Train winprob LightGBM model and export ONNX.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--out", type=Path, default=Path("ml/artifacts/winprob.onnx"))
    parser.add_argument("--no-synthetic", action="store_true")
    args = parser.parse_args()
    return train_and_export(args.data_dir, args.out, allow_synthetic=not args.no_synthetic)


if __name__ == "__main__":
    raise SystemExit(main())
