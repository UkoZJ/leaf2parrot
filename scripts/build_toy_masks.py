from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import leaf2target


RAW_DIR = ROOT / "data" / "01_raw"
TOY_MASK_DIR = RAW_DIR / "toy_masks"


def save_mask(path: Path, mask: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((mask > 0).astype(np.uint8) * 255).save(path)


def main() -> None:
    source_rgba = leaf2target.read_image_rgba(RAW_DIR / "input_leaf.jpg")
    target_rgba = leaf2target.read_image_rgba(RAW_DIR / "input_target_parrot.png")

    source_auto = leaf2target.automatic_mask(source_rgba, threshold=20.0, keep_all_components=False)
    target_auto = leaf2target.automatic_mask(target_rgba, threshold=20.0, keep_all_components=False)

    source_manual = cv2.erode(source_auto, np.ones((17, 17), np.uint8), iterations=1)
    source_manual = leaf2target.fill_holes(leaf2target.largest_component(source_manual))

    target_manual = cv2.erode(target_auto, np.ones((5, 5), np.uint8), iterations=1)
    target_manual = leaf2target.fill_holes(leaf2target.largest_component(target_manual))

    target_blank = np.zeros_like(target_auto, dtype=np.uint8)

    save_mask(TOY_MASK_DIR / "source_mask_manual.png", source_manual)
    save_mask(TOY_MASK_DIR / "target_mask_manual.png", target_manual)
    save_mask(TOY_MASK_DIR / "target_mask_blank.png", target_blank)

    print(f"Wrote toy masks to {TOY_MASK_DIR}")


if __name__ == "__main__":
    main()
