"""Train situational Build Ranker regressor (LightGBM -> ONNX).

Contract: ml/contract.json -> models.build_ranker
  Input:  `features` float32 [batch, 18]
  Output: `score` float32 [batch, 1]

Usage:
  python3 -m ml.train_build_ranker --data-dir data --out ml/artifacts/build_ranker.onnx
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from ml.features import (
    BUILD_RANKER_FEATURES,
    CONTRACT,
    baseline_build_ranker_score,
    build_ranker_dataset_with_meta,
    load_cached_matches,
    make_synthetic_match_pair,
)


def _rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true.astype(np.float32) - y_pred.astype(np.float32)) ** 2)))


def _match_level_split_indices(
    metas: list[dict[str, object]],
    val_ratio: float = 0.2,
    seed: int = 42,
) -> tuple[list[int], list[int]]:
    """Split strictly by match_id to prevent same-match validation leakage."""
    match_ids = sorted({str(m["match_id"]) for m in metas})
    if len(match_ids) < 2:
        all_idx = list(range(len(metas)))
        return all_idx, all_idx

    rng = np.random.default_rng(seed)
    rng.shuffle(match_ids)
    n_val = max(1, min(len(match_ids) - 1, int(round(len(match_ids) * val_ratio))))
    val_ids = set(match_ids[:n_val])

    train_idx = [i for i, m in enumerate(metas) if str(m["match_id"]) not in val_ids]
    val_idx = [i for i, m in enumerate(metas) if str(m["match_id"]) in val_ids]
    return train_idx, val_idx


def _compute_sample_weights(metas: list[dict[str, object]]) -> np.ndarray:
    weights = []
    for m in metas:
        if m.get("in_pool"):
            weights.append(3.0)
        elif str(m.get("archetype", "")) in ("marksman", "bruiser", "skirmisher"):
            weights.append(1.0)
        else:
            weights.append(0.3)
    return np.asarray(weights, dtype=np.float32)


def train_and_export(data_dir: Path, out_path: Path, allow_synthetic: bool = True) -> int:
    pairs = load_cached_matches(data_dir)
    if not pairs:
        if not allow_synthetic:
            print(f"[build_ranker] No cached BR1_* matches found in {data_dir}.", file=sys.stderr)
            return 1
        print(f"[build_ranker] No cached BR1_* matches in {data_dir}; using synthetic fixture.")
        pairs = [make_synthetic_match_pair()]

    X, y, metas = build_ranker_dataset_with_meta(pairs)
    if len(X) == 0:
        print("[build_ranker] Zero tracked item purchases found; falling back to synthetic fixture.")
        X, y, metas = build_ranker_dataset_with_meta([make_synthetic_match_pair()])

    tr_idx, val_idx = _match_level_split_indices(metas, val_ratio=0.2, seed=42)
    X_tr, y_tr = X[tr_idx], y[tr_idx]
    w_tr = _compute_sample_weights([metas[i] for i in tr_idx])
    X_val, y_val = X[val_idx], y[val_idx]

    base_pred = baseline_build_ranker_score(X_val)
    base_rmse = _rmse(y_val, base_pred)
    print(
        f"[build_ranker] Loaded {len(pairs)} matches | rows={len(X)} (train={len(X_tr)}, val={len(X_val)}, split=match_level) "
        f"| features={len(BUILD_RANKER_FEATURES)}"
    )
    print(f"[build_ranker] Baseline heuristic | val_rmse={base_rmse:.4f}")

    try:
        import lightgbm as lgb
        import onnxmltools
        from onnxmltools.convert.common.data_types import FloatTensorType
    except ImportError as exc:
        print(
            f"[build_ranker] Optional training/export dependency missing ({exc}).\n"
            "               Install with: uv pip install -r ml/requirements.txt\n"
            "               Or run ml/notebooks/02_train_build_ranker_onnx.ipynb in Google Colab.\n"
            "               Graceful fallback: validated feature pipeline and baseline scorer only.",
            file=sys.stderr,
        )
        return 0

    spec = CONTRACT["models"]["build_ranker"]
    opset = int(spec["opset_version"])
    n_features = len(BUILD_RANKER_FEATURES)

    min_child = min(max(25, len(X_tr) // 80), max(1, len(X_tr) // 4))
    model = lgb.LGBMRegressor(
        objective="regression",
        max_depth=4,
        num_leaves=10,
        min_child_samples=min_child,
        reg_alpha=1.0,
        reg_lambda=5.0,
        learning_rate=0.03,
        n_estimators=220,
        subsample=0.85,
        subsample_freq=1,
        colsample_bytree=0.85,
        monotone_constraints=[0] * 17 + [1],
        random_state=42,
        verbose=-1,
    )
    model.fit(X_tr, y_tr, sample_weight=w_tr)

    val_pred = model.predict(X_val)
    val_rmse = _rmse(y_val, val_pred)
    print(f"[build_ranker] LightGBM (split=match_level, monotone_tag=True) | val_rmse={val_rmse:.4f}")

    onnx_model = onnxmltools.convert_lightgbm(
        model,
        initial_types=[(spec["input"]["name"], FloatTensorType([None, n_features]))],
        target_opset=opset,
    )

    out_name = spec["outputs"][0]["name"]
    if onnx_model.graph.output:
        old_name = onnx_model.graph.output[0].name
        for node in onnx_model.graph.node:
            for i, out_n in enumerate(node.output):
                if out_n == old_name:
                    node.output[i] = out_name
        onnx_model.graph.output[0].name = out_name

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
                "outputs": [out_name],
                "features": BUILD_RANKER_FEATURES,
                "num_matches": len(pairs),
                "num_rows": int(len(X)),
                "split": "match_level",
                "val_rmse": round(val_rmse, 5),
                "baseline_val_rmse": round(base_rmse, 5),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[build_ranker] Exported ONNX -> {out_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Train build_ranker LightGBM model and export ONNX.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--out", type=Path, default=Path("ml/artifacts/build_ranker.onnx"))
    parser.add_argument("--no-synthetic", action="store_true")
    args = parser.parse_args()
    return train_and_export(args.data_dir, args.out, allow_synthetic=not args.no_synthetic)


if __name__ == "__main__":
    raise SystemExit(main())
