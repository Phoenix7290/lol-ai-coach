"""Offline validation of ML contract, feature extraction, blunder detection & build ranking.

Runs cleanly without GPU or heavy ML dependencies against cached data/BR1_* matches
(falling back to a synthetic fixture if data/ is empty). If ONNX artifacts and
onnxruntime are present, also validates real ONNX inference shapes & dtypes.

Usage:
  python3 -m ml.validate_offline --data-dir data
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, Any

import numpy as np

from ml.features import (
    BUILD_RANKER_FEATURES,
    CONTRACT,
    WINPROB_FEATURES,
    assert_finite,
    baseline_build_ranker_score,
    baseline_winprob_score,
    build_ranker_dataset,
    build_winprob_dataset,
    classify_winprob_deltas,
    extract_winprob_rows_from_match,
    load_cached_matches,
    make_build_ranker_vector,
    make_synthetic_match_pair,
)


def _check_contract_consistency() -> None:
    wp = CONTRACT["models"]["winprob"]
    br = CONTRACT["models"]["build_ranker"]
    assert wp["input"]["shape"][1] == len(WINPROB_FEATURES) == 16, "winprob feature count mismatch"
    assert br["input"]["shape"][1] == len(BUILD_RANKER_FEATURES) == 18, "build_ranker feature count mismatch"
    assert wp["input"]["dtype"] == "float32"
    assert br["input"]["dtype"] == "float32"
    assert [o["name"] for o in wp["outputs"]] == ["label", "probabilities"]
    assert [o["name"] for o in br["outputs"]] == ["score"]


def _validate_optional_onnx(onnx_dir: Path, X_wp: np.ndarray, X_br: np.ndarray) -> Dict[str, Any]:
    report: Dict[str, Any] = {"checked": False}
    wp_path = onnx_dir / "winprob.onnx"
    br_path = onnx_dir / "build_ranker.onnx"
    if not wp_path.exists() and not br_path.exists():
        return report
    try:
        import onnxruntime as ort
    except ImportError:
        report["note"] = "onnxruntime not installed locally"
        return report

    report["checked"] = True
    if wp_path.exists():
        sess = ort.InferenceSession(str(wp_path), providers=["CPUExecutionProvider"])
        out = sess.run(["label", "probabilities"], {"features": X_wp[:4].astype(np.float32)})
        assert out[0].shape == (4,)
        assert out[1].shape == (4, 2)
        report["winprob_onnx"] = "OK"
    if br_path.exists():
        sess = ort.InferenceSession(str(br_path), providers=["CPUExecutionProvider"])
        out = sess.run(["score"], {"features": X_br[:4].astype(np.float32)})
        assert out[0].shape == (4, 1)
        report["build_ranker_onnx"] = "OK"
    return report


def validate(data_dir: Path, onnx_dir: Path) -> Dict[str, Any]:
    _check_contract_consistency()

    pairs = load_cached_matches(data_dir)
    source = "cached_br1"
    if not pairs:
        pairs = [make_synthetic_match_pair()]
        source = "synthetic_fixture"

    X_wp, y_wp, metas_wp = build_winprob_dataset(pairs)
    X_br, y_br = build_ranker_dataset(pairs)
    assert X_wp.shape[1] == 16 and len(X_wp) == len(y_wp) == len(metas_wp)
    assert X_br.shape[1] == 18 and len(X_br) == len(y_br)
    assert_finite(X_wp, "X_winprob")
    assert_finite(X_br, "X_build_ranker")

    probs = baseline_winprob_score(X_wp)
    assert np.all((probs >= 0.0) & (probs <= 1.0))
    brier = float(np.mean((probs - y_wp.astype(np.float32)) ** 2))
    acc = float(np.mean((probs >= 0.5) == y_wp))

    # Blunder detection smoke check on the first match (team 100)
    m0, t0 = pairs[0]
    X_m0, _, metas_m0 = extract_winprob_rows_from_match(m0, t0, perspective_team=100)
    p_m0 = baseline_winprob_score(X_m0)
    curve = [(float(meta["minute"]), float(p)) for meta, p in zip(metas_m0, p_m0)]
    events = classify_winprob_deltas(curve)
    severity_counts = {"blunder": 0, "inaccuracy": 0, "key_play": 0}
    for e in events:
        severity_counts[e.severity] += 1

    # Situational ranking sanity check: Mortal Reminder should outscore Stormrazor vs heavy heal
    heavy_heal_enemies = ["Aatrox", "DrMundo", "Soraka", "Vladimir", "Warwick"]
    v_mortal = make_build_ranker_vector("MissFortune", 18.0, 0.0, heavy_heal_enemies, 1, 2, 3033)
    v_storm = make_build_ranker_vector("MissFortune", 18.0, 0.0, heavy_heal_enemies, 1, 2, 3095)
    s_mortal = float(baseline_build_ranker_score(v_mortal)[0])
    s_storm = float(baseline_build_ranker_score(v_storm)[0])
    assert s_mortal > s_storm, f"Expected Mortal Reminder ({s_mortal:.3f}) > Stormrazor ({s_storm:.3f}) vs heavy heal"

    br_preds = baseline_build_ranker_score(X_br) if len(X_br) else np.zeros((0,), dtype=np.float32)
    br_rmse = float(np.sqrt(np.mean((br_preds - y_br) ** 2))) if len(X_br) else 0.0

    onnx_check = _validate_optional_onnx(onnx_dir, X_wp, X_br) if len(X_br) else {"checked": False}

    summary = {
        "status": "PASS",
        "source": source,
        "matches": len(pairs),
        "winprob": {
            "rows": int(len(X_wp)),
            "features": 16,
            "baseline_brier": round(brier, 4),
            "baseline_acc": round(acc, 4),
            "sample_match_id": m0.get("metadata", {}).get("matchId", "unknown"),
            "sample_events": severity_counts,
        },
        "build_ranker": {
            "rows": int(len(X_br)),
            "features": 18,
            "baseline_rmse": round(br_rmse, 4),
            "heavy_heal_check": {
                "mortal_reminder_3033": round(s_mortal, 4),
                "stormrazor_3095": round(s_storm, 4),
            },
        },
        "onnx_artifacts": onnx_check,
    }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline validation for LoL AI Coach ML pipeline.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--onnx-dir", type=Path, default=Path("ml/artifacts"))
    args = parser.parse_args()
    summary = validate(args.data_dir, args.onnx_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
