"""Tests for ml/ contract, feature extraction, blunder detection & offline validation.

Compatible with both `pytest` and stdlib `python3 -m unittest`.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np

from ml.features import (
    BUILD_RANKER_FEATURES,
    CHAMPION_POOL,
    CONTRACT,
    WINPROB_FEATURES,
    baseline_build_ranker_score,
    baseline_winprob_score,
    classify_winprob_deltas,
    extract_build_ranker_rows_from_match,
    extract_winprob_rows_from_match,
    make_build_ranker_vector,
    make_synthetic_match_pair,
)
from ml.validate_offline import validate

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestMLPipeline(unittest.TestCase):
    def test_contract_schema_and_compliance(self) -> None:
        self.assertTrue(CONTRACT["compliance"]["riot_tos_vanguard"])
        self.assertTrue(CONTRACT["compliance"]["zero_riot_api_key"])
        self.assertTrue(CONTRACT["compliance"]["zero_hidden_live_info"])
        self.assertEqual(set(CHAMPION_POOL.keys()), {"MissFortune", "Kaisa", "Jax", "Trundle"})

        wp = CONTRACT["models"]["winprob"]
        br = CONTRACT["models"]["build_ranker"]
        self.assertEqual(wp["input"]["name"], "features")
        self.assertEqual(wp["input"]["shape"], ["batch", 16])
        self.assertEqual(len(WINPROB_FEATURES), 16)
        self.assertEqual([o["name"] for o in wp["outputs"]], ["label", "probabilities"])

        self.assertEqual(br["input"]["name"], "features")
        self.assertEqual(br["input"]["shape"], ["batch", 18])
        self.assertEqual(len(BUILD_RANKER_FEATURES), 18)
        self.assertEqual([o["name"] for o in br["outputs"]], ["score"])

    def test_winprob_extraction_synthetic(self) -> None:
        m, t = make_synthetic_match_pair()
        X, y, metas = extract_winprob_rows_from_match(m, t, perspective_team=100)
        self.assertEqual(X.dtype, np.float32)
        self.assertEqual(y.dtype, np.int64)
        self.assertEqual(X.shape, (26, 16))
        self.assertTrue(np.all(y == 1))
        self.assertTrue(np.isfinite(X).all())
        # Verify final frame reflects blue tower destroyed (BUILDING_KILL teamId=200), dragon, and baron
        last = X[-1]
        self.assertGreater(last[1], 0.0)   # gold_diff
        self.assertEqual(last[6], 1.0)     # towers_diff
        self.assertEqual(last[8], 1.0)     # dragons_diff
        self.assertEqual(last[9], 1.0)     # barons_diff
        self.assertEqual(len(metas), 26)

    def test_blunder_classification_thresholds(self) -> None:
        curve = [(10.0, 0.55), (11.0, 0.42), (12.0, 0.36), (13.0, 0.48), (14.0, 0.50)]
        events = classify_winprob_deltas(curve)
        self.assertEqual([e.severity for e in events], ["blunder", "inaccuracy", "key_play"])
        self.assertAlmostEqual(events[0].delta, -0.13, places=4)

    def test_build_ranker_counter_tags(self) -> None:
        heal_comp = ["Aatrox", "DrMundo", "Soraka", "Vladimir", "Warwick"]
        v_mortal = make_build_ranker_vector("MissFortune", 18.0, 500.0, heal_comp, 1, 2, 3033)
        v_storm = make_build_ranker_vector("MissFortune", 18.0, 500.0, heal_comp, 1, 2, 3095)
        self.assertEqual(v_mortal.shape, (18,))
        self.assertEqual(v_mortal.dtype, np.float32)
        self.assertGreater(float(baseline_build_ranker_score(v_mortal)[0]), float(baseline_build_ranker_score(v_storm)[0]))

        cc_comp = ["Malzahar", "Skarner", "Vi", "Lissandra", "Nautilus"]
        v_qss = make_build_ranker_vector("Kaisa", 20.0, -500.0, cc_comp, 2, 2, 3139)
        v_ie = make_build_ranker_vector("Kaisa", 20.0, -500.0, cc_comp, 2, 2, 3031)
        self.assertGreater(float(baseline_build_ranker_score(v_qss)[0]), float(baseline_build_ranker_score(v_ie)[0]))

    def test_build_ranker_extraction_synthetic(self) -> None:
        m, t = make_synthetic_match_pair()
        X, y = extract_build_ranker_rows_from_match(m, t)
        self.assertEqual(X.shape, (3, 18))
        self.assertEqual(y.shape, (3,))
        self.assertTrue(np.isfinite(X).all())
        self.assertTrue(np.all((y >= 0.0) & (y <= 1.0)))

    def test_winprob_monotonicity(self) -> None:
        even = np.zeros((1, 16), dtype=np.float32)
        ahead = even.copy()
        ahead[0, 1] = 5000.0
        ahead[0, 9] = 1.0
        behind = even.copy()
        behind[0, 1] = -5000.0
        behind[0, 6] = -3.0
        p_even = float(baseline_winprob_score(even)[0])
        p_ahead = float(baseline_winprob_score(ahead)[0])
        p_behind = float(baseline_winprob_score(behind)[0])
        self.assertAlmostEqual(p_even, 0.5, places=4)
        self.assertGreater(p_ahead, p_even)
        self.assertLess(p_behind, p_even)

    def test_notebooks_valid_json(self) -> None:
        for nb_name in ("01_train_winprob_onnx.ipynb", "02_train_build_ranker_onnx.ipynb"):
            nb_path = REPO_ROOT / "ml" / "notebooks" / nb_name
            self.assertTrue(nb_path.exists(), f"Missing {nb_path}")
            nb = json.loads(nb_path.read_text(encoding="utf-8"))
            self.assertEqual(nb["nbformat"], 4)
            self.assertGreaterEqual(len(nb["cells"]), 4)
            raw = nb_path.read_text(encoding="utf-8")
            self.assertNotIn("RGAPI-", raw)

    def test_offline_validation_against_repo_data(self) -> None:
        summary = validate(REPO_ROOT / "data", REPO_ROOT / "ml" / "artifacts")
        self.assertEqual(summary["status"], "PASS")
        self.assertGreaterEqual(summary["matches"], 1)
        self.assertEqual(summary["winprob"]["features"], 16)
        self.assertEqual(summary["build_ranker"]["features"], 18)


if __name__ == "__main__":
    unittest.main()
