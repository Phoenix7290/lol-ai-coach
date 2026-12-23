"""LoL AI Coach offline tabular ML package (LightGBM -> ONNX)."""

from pathlib import Path

CONTRACT_PATH = Path(__file__).resolve().parent / "contract.json"

__all__ = ["CONTRACT_PATH"]
