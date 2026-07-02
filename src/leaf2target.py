from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = PROJECT_ROOT / "data" / "01_raw" / "input_leaf.jpg"
DEFAULT_TARGET = PROJECT_ROOT / "data" / "01_raw" / "input_target_parrot.png"
DEFAULT_INTERMEDIATE_DIR = PROJECT_ROOT / "data" / "02_intermediate"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "03_outputs"


@dataclass(frozen=True)
class RunConfig:
    source: str
    target: str
    source_mask: str | None
    source_uses_background: bool
    source_mask_ignored: bool
    target_mask: str | None
    target_uses_background: bool
    target_mask_ignored: bool
    target_score_mode: str
    resolved_target_score_mode: str
    keep_all_components: bool
    source_threshold: float
    target_threshold: float
    mask_threshold: int
    crop_margin: int
    intermediate_dir: str
    output_dir: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Reconstruct a target silhouette using every foreground pixel from a "
            "source image exactly once."
        )
    )
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--target", type=Path, default=DEFAULT_TARGET)
    parser.add_argument(
        "--source-mask",
        type=Path,
        default=None,
        help="Optional mask image. Non-black or non-transparent pixels are foreground.",
    )
    parser.add_argument(
        "--source-uses-background",
        action="store_true",
        help="Use all source image pixels, including background, as the reconstruction pool.",
    )
    parser.add_argument(
        "--target-mask",
        type=Path,
        default=None,
        help="Optional mask image. Ignored when --target-uses-background is set.",
    )
    parser.add_argument(
        "--target-uses-background",
        action="store_true",
        help="Use target background only as scoring context while keeping the output transparent outside the silhouette.",
    )
    parser.add_argument(
        "--target-score-mode",
        choices=("auto", "natural", "pixel"),
        default="auto",
        help="Target scoring mode. Auto detects pixel-like icons versus natural images.",
    )
    parser.add_argument(
        "--keep-all-components",
        action="store_true",
        help="Keep all detected foreground components instead of only the largest.",
    )
    parser.add_argument("--source-threshold", type=float, default=20.0)
    parser.add_argument("--target-threshold", type=float, default=20.0)
    parser.add_argument("--mask-threshold", type=int, default=0)
    parser.add_argument("--crop-margin", type=int, default=8)
    parser.add_argument("--intermediate-dir", type=Path, default=DEFAULT_INTERMEDIATE_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser.parse_args()


def read_image_rgba(path: Path) -> np.ndarray:
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {path}")
    return np.array(Image.open(path).convert("RGBA"))


def largest_component(mask: np.ndarray) -> np.ndarray:
    mask = (mask > 0).astype(np.uint8)
    num, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    if num <= 1:
        return mask
    largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return (labels == largest).astype(np.uint8)


def fill_holes(mask: np.ndarray) -> np.ndarray:
    mask = (mask > 0).astype(np.uint8)
    padded = np.pad(mask, 1, mode="constant", constant_values=0)
    flood = padded.copy()
    flood_mask = np.zeros((flood.shape[0] + 2, flood.shape[1] + 2), dtype=np.uint8)
    cv2.floodFill(flood, flood_mask, (0, 0), 1)
    holes = (flood == 0).astype(np.uint8)
    filled = np.maximum(padded, holes)
    return filled[1:-1, 1:-1].astype(np.uint8)


def load_mask(path: Path, expected_shape: tuple[int, int], threshold: int) -> np.ndarray:
    rgba = read_image_rgba(path)
    if rgba.shape[:2] != expected_shape:
        raise ValueError(
            f"Mask {path} has shape {rgba.shape[:2]}, expected {expected_shape}."
        )

    alpha = rgba[..., 3]
    rgb = rgba[..., :3]
    non_black = np.any(rgb > threshold, axis=2)

    if np.any(alpha < 255):
        mask = alpha > threshold
    else:
        mask = non_black

    return mask.astype(np.uint8)


def border_background_color(rgb: np.ndarray) -> np.ndarray:
    border = np.concatenate(
        [rgb[0, :, :], rgb[-1, :, :], rgb[:, 0, :], rgb[:, -1, :]], axis=0
    )
    return np.median(border, axis=0)


def automatic_mask(
    rgba: np.ndarray,
    threshold: float,
    keep_all_components: bool,
) -> np.ndarray:
    alpha = rgba[..., 3]
    if np.any(alpha < 255):
        mask = alpha > 0
    else:
        rgb = rgba[..., :3]
        bg_color = border_background_color(rgb)
        distance = np.linalg.norm(
            rgb.astype(np.int16) - bg_color.astype(np.int16), axis=2
        )
        mask = distance > threshold

    mask = mask.astype(np.uint8)
    kernel = np.ones((5, 5), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = fill_holes(mask)
    if not keep_all_components:
        mask = largest_component(mask)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = fill_holes(mask)
    return mask.astype(np.uint8)


def resolve_mask(
    rgba: np.ndarray,
    mask_path: Path | None,
    threshold: float,
    keep_all_components: bool,
    manual_mask_threshold: int,
) -> np.ndarray:
    if mask_path is not None:
        mask = load_mask(mask_path, rgba.shape[:2], manual_mask_threshold)
        return fill_holes(mask)
    return automatic_mask(rgba, threshold, keep_all_components)


def crop_to_mask(
    rgb: np.ndarray,
    mask: np.ndarray,
    margin: int,
) -> tuple[np.ndarray, np.ndarray]:
    ys, xs = np.where(mask > 0)
    if len(xs) == 0 or len(ys) == 0:
        raise ValueError("Mask has no foreground pixels.")
    y0 = max(0, int(ys.min()) - margin)
    y1 = min(mask.shape[0], int(ys.max()) + 1 + margin)
    x0 = max(0, int(xs.min()) - margin)
    x1 = min(mask.shape[1], int(xs.max()) + 1 + margin)
    return rgb[y0:y1, x0:x1].copy(), mask[y0:y1, x0:x1].copy()


def full_mask(shape: tuple[int, int]) -> np.ndarray:
    return np.ones(shape, dtype=np.uint8)


def force_mask_area(mask: np.ndarray, target_area: int) -> np.ndarray:
    mask = (mask > 0).astype(np.uint8)
    current_area = int(mask.sum())
    if current_area == target_area:
        return mask
    if current_area == 0:
        raise ValueError("Cannot resize an empty target mask.")

    if current_area < target_area:
        diff = target_area - current_area
        outside = (1 - mask).astype(np.uint8)
        if int(outside.sum()) < diff:
            raise ValueError(
                "Mask canvas is too small to expand to the requested area."
            )
        distance = cv2.distanceTransform(outside, cv2.DIST_L2, 5)
        coords = np.argwhere(mask == 0)
        values = distance[mask == 0]
        to_add = coords[np.argsort(values)[:diff]]
        mask = mask.copy()
        mask[to_add[:, 0], to_add[:, 1]] = 1
    else:
        diff = current_area - target_area
        distance = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
        coords = np.argwhere(mask > 0)
        values = distance[mask > 0]
        to_remove = coords[np.argsort(values)[:diff]]
        mask = mask.copy()
        mask[to_remove[:, 0], to_remove[:, 1]] = 0
    return mask.astype(np.uint8)


def pad_canvas_for_area(
    rgb: np.ndarray,
    mask: np.ndarray,
    target_area: int,
) -> tuple[np.ndarray, np.ndarray]:
    current_area = int(mask.sum())
    missing = target_area - current_area
    if missing <= 0 or int((mask == 0).sum()) >= missing:
        return rgb, mask

    height, width = mask.shape
    padding = 1
    while (height + 2 * padding) * (width + 2 * padding) - current_area < missing:
        padding *= 2

    padded_rgb = np.pad(
        rgb,
        ((padding, padding), (padding, padding), (0, 0)),
        mode="constant",
        constant_values=0,
    )
    padded_mask = np.pad(
        mask,
        ((padding, padding), (padding, padding)),
        mode="constant",
        constant_values=0,
    )
    return padded_rgb, padded_mask


def make_rgba(rgb: np.ndarray, mask: np.ndarray) -> np.ndarray:
    rgba = np.zeros((rgb.shape[0], rgb.shape[1], 4), dtype=np.uint8)
    rgba[..., :3] = rgb
    rgba[..., 3] = (mask > 0).astype(np.uint8) * 255
    rgba[mask == 0, :3] = 0
    return rgba


def normalize_on_foreground(values: np.ndarray, foreground: np.ndarray) -> np.ndarray:
    out = np.zeros_like(values, dtype=np.float32)
    foreground_values = values[foreground]
    if foreground_values.size == 0:
        return out
    minimum = float(foreground_values.min())
    maximum = float(foreground_values.max())
    if maximum > minimum:
        out[foreground] = (values[foreground] - minimum) / (maximum - minimum)
    return out


def gradient_magnitude(values: np.ndarray) -> np.ndarray:
    sx = cv2.Sobel(values, cv2.CV_32F, 1, 0, ksize=3)
    sy = cv2.Sobel(values, cv2.CV_32F, 0, 1, ksize=3)
    return np.hypot(sx, sy)


def local_std(gray: np.ndarray, sigma: float) -> np.ndarray:
    mean = cv2.GaussianBlur(gray, (0, 0), sigma)
    mean_square = cv2.GaussianBlur(gray**2, (0, 0), sigma)
    return np.sqrt(np.clip(mean_square - mean**2, 0, None))


def build_natural_target_score(target_rgb: np.ndarray, target_mask: np.ndarray) -> np.ndarray:
    foreground = target_mask > 0
    gray = cv2.cvtColor(target_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)

    blur_1 = cv2.GaussianBlur(gray, (0, 0), 1)
    blur_2 = cv2.GaussianBlur(gray, (0, 0), 3)
    blur_3 = cv2.GaussianBlur(gray, (0, 0), 6)
    dog = blur_1 - blur_3
    inverse_luminance = 255 - gray

    hsv = cv2.cvtColor(target_rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    low_saturation = 255 - hsv[:, :, 1]

    score = (
        0.45 * normalize_on_foreground(inverse_luminance, foreground)
        + 0.18 * normalize_on_foreground(gradient_magnitude(blur_1), foreground)
        + 0.10 * normalize_on_foreground(gradient_magnitude(blur_2), foreground)
        + 0.05 * normalize_on_foreground(gradient_magnitude(blur_3), foreground)
        + 0.10 * normalize_on_foreground(local_std(gray, 2), foreground)
        + 0.04 * normalize_on_foreground(local_std(gray, 5), foreground)
        + 0.06 * normalize_on_foreground(np.abs(dog), foreground)
        + 0.06
        * (
            normalize_on_foreground(low_saturation, foreground)
            * normalize_on_foreground(inverse_luminance, foreground)
        )
    )
    score[~foreground] = 0
    return score


def build_pixel_target_score(target_rgb: np.ndarray, target_mask: np.ndarray) -> np.ndarray:
    foreground = target_mask > 0
    gray = cv2.cvtColor(target_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    gray[~foreground] = 0

    rgb = target_rgb.astype(np.int16)
    transition = np.zeros(target_mask.shape, dtype=np.float32)

    diff_down = np.any(rgb[1:, :, :] != rgb[:-1, :, :], axis=2).astype(np.float32)
    diff_right = np.any(rgb[:, 1:, :] != rgb[:, :-1, :], axis=2).astype(np.float32)
    transition[1:, :] += diff_down
    transition[:-1, :] += diff_down
    transition[:, 1:] += diff_right
    transition[:, :-1] += diff_right
    transition *= foreground

    distance_inside = cv2.distanceTransform(target_mask.astype(np.uint8), cv2.DIST_L1, 3)
    boundary_emphasis = np.zeros_like(distance_inside, dtype=np.float32)
    boundary_emphasis[foreground] = 1.0 / (1.0 + distance_inside[foreground])

    quantized = (target_rgb // 16).astype(np.uint8)
    foreground_colors = quantized[foreground].reshape(-1, 3)
    rarity = np.zeros(target_mask.shape, dtype=np.float32)
    if len(foreground_colors) > 0:
        unique_colors, counts = np.unique(foreground_colors, axis=0, return_counts=True)
        inverse_counts = 1.0 / counts.astype(np.float32)
        for color, weight in zip(unique_colors, inverse_counts, strict=False):
            matches = np.all(quantized == color, axis=2) & foreground
            rarity[matches] = weight

    score = (
        0.30 * normalize_on_foreground(255 - gray, foreground)
        + 0.30 * normalize_on_foreground(transition, foreground)
        + 0.20 * normalize_on_foreground(boundary_emphasis, foreground)
        + 0.20 * normalize_on_foreground(rarity, foreground)
    )
    score[~foreground] = 0
    return score


def resolve_target_score_mode(
    target_rgb: np.ndarray,
    target_mask: np.ndarray,
    requested_mode: str,
) -> str:
    if requested_mode != "auto":
        return requested_mode

    foreground = target_mask > 0
    foreground_pixels = target_rgb[foreground]
    if len(foreground_pixels) == 0:
        return "natural"

    quantized = (foreground_pixels // 16).astype(np.uint8)
    unique_colors = len(np.unique(quantized, axis=0))
    unique_fraction = unique_colors / max(len(foreground_pixels), 1)

    flat_pixels = 0
    same_neighbor_checks = 0
    rgb = target_rgb
    for dy, dx in ((1, 0), (0, 1)):
        src = foreground[:-dy or None, :-dx or None]
        dst = foreground[dy:, dx:]
        valid = src & dst
        if np.any(valid):
            a = rgb[:-dy or None, :-dx or None][valid]
            b = rgb[dy:, dx:][valid]
            flat_pixels += int(np.count_nonzero(np.all(a == b, axis=1)))
            same_neighbor_checks += int(np.count_nonzero(valid))

    flat_fraction = flat_pixels / max(same_neighbor_checks, 1)
    if unique_colors <= 64 and unique_fraction <= 0.02 and flat_fraction >= 0.65:
        return "pixel"
    return "natural"


def build_target_score(
    target_rgb: np.ndarray,
    target_mask: np.ndarray,
    score_mode: str,
) -> np.ndarray:
    if score_mode == "pixel":
        return build_pixel_target_score(target_rgb, target_mask)
    return build_natural_target_score(target_rgb, target_mask)


def write_mask(path: Path, mask: np.ndarray) -> None:
    Image.fromarray((mask > 0).astype(np.uint8) * 255).save(path)


def write_score_map(path: Path, score: np.ndarray, mask: np.ndarray) -> None:
    scaled = normalize_on_foreground(score, mask > 0)
    Image.fromarray(np.round(scaled * 255).astype(np.uint8)).save(path)


def write_rgb_reference(path: Path, rgb: np.ndarray, mask: np.ndarray) -> None:
    reference = rgb.copy()
    reference[mask == 0] = 0
    Image.fromarray(reference).save(path)


def foreground_stats(source_rgba: np.ndarray, synthetic_rgba: np.ndarray) -> list[list[object]]:
    source_fg = source_rgba[source_rgba[..., 3] > 0][:, :3]
    synthetic_fg = synthetic_rgba[synthetic_rgba[..., 3] > 0][:, :3]
    rows: list[list[object]] = []

    for index, channel in enumerate(["R", "G", "B"]):
        source_values = source_fg[:, index]
        synthetic_values = synthetic_fg[:, index]
        for stat_name, func in [
            ("Mean", np.mean),
            ("Median", np.median),
            ("Std", np.std),
            ("Min", np.min),
            ("Max", np.max),
        ]:
            source_stat = float(func(source_values))
            synthetic_stat = float(func(synthetic_values))
            rows.append(
                [channel, stat_name, source_stat, synthetic_stat, synthetic_stat - source_stat]
            )

    source_luminance = (
        0.2126 * source_fg[:, 0] + 0.7152 * source_fg[:, 1] + 0.0722 * source_fg[:, 2]
    )
    synthetic_luminance = (
        0.2126 * synthetic_fg[:, 0]
        + 0.7152 * synthetic_fg[:, 1]
        + 0.0722 * synthetic_fg[:, 2]
    )
    for stat_name, func in [
        ("Mean", np.mean),
        ("Median", np.median),
        ("Std", np.std),
        ("Min", np.min),
        ("Max", np.max),
    ]:
        source_stat = float(func(source_luminance))
        synthetic_stat = float(func(synthetic_luminance))
        rows.append(
            ["Luminance", stat_name, source_stat, synthetic_stat, synthetic_stat - source_stat]
        )

    return rows


def write_stats(path: Path, rows: list[list[object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(
            [
                "Variable",
                "Statistic",
                "Source pixels used",
                "Synthetic target foreground",
                "Difference",
            ]
        )
        writer.writerows(rows)


def reconstruct(source_rgb: np.ndarray, target_mask: np.ndarray, score: np.ndarray) -> np.ndarray:
    source_pixels = source_rgb.reshape(-1, 3)
    source_luminance = (
        0.2126 * source_pixels[:, 0]
        + 0.7152 * source_pixels[:, 1]
        + 0.0722 * source_pixels[:, 2]
    )
    source_sorted = source_pixels[np.argsort(source_luminance)]

    foreground = target_mask > 0
    target_coords = np.argwhere(foreground)
    target_values = score[foreground]
    target_order = np.lexsort((target_coords[:, 1], target_coords[:, 0], -target_values))
    target_sorted = target_coords[target_order]
    if len(source_sorted) != len(target_sorted):
        raise ValueError(
            f"Source pixel count ({len(source_sorted)}) does not match target "
            f"foreground count ({len(target_sorted)})."
        )

    out_rgb = np.zeros((target_mask.shape[0], target_mask.shape[1], 3), dtype=np.uint8)
    out_rgb[target_sorted[:, 0], target_sorted[:, 1]] = source_sorted
    return out_rgb


def run(args: argparse.Namespace) -> None:
    source_path = args.source.resolve()
    target_path = args.target.resolve()
    intermediate_dir = args.intermediate_dir.resolve()
    output_dir = args.output_dir.resolve()
    intermediate_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    source_rgba_input = read_image_rgba(source_path)
    target_rgba_input = read_image_rgba(target_path)

    source_mask_requested = (
        str(args.source_mask.resolve()) if args.source_mask is not None else None
    )
    source_mask_path = Path(source_mask_requested) if source_mask_requested else None
    source_mask = resolve_mask(
        source_rgba_input,
        None if args.source_uses_background else source_mask_path,
        args.source_threshold,
        args.keep_all_components,
        args.mask_threshold,
    )
    target_mask_requested = (
        str(args.target_mask.resolve()) if args.target_mask is not None else None
    )
    target_mask_path = Path(target_mask_requested) if target_mask_requested else None
    target_mask = resolve_mask(
        target_rgba_input,
        None if args.target_uses_background else target_mask_path,
        args.target_threshold,
        args.keep_all_components,
        args.mask_threshold,
    )

    source_rgb = source_rgba_input[..., :3].copy()
    target_rgb = target_rgba_input[..., :3].copy()
    if args.source_uses_background:
        source_mask = full_mask(source_rgba_input.shape[:2])
    else:
        source_rgb[source_mask == 0] = 0

    source_area = int(source_mask.sum())
    if source_area == 0:
        raise ValueError("Source mask has no foreground pixels.")

    target_crop_rgb, target_crop_mask = crop_to_mask(target_rgb, target_mask, args.crop_margin)
    if not args.target_uses_background:
        target_crop_rgb[target_crop_mask == 0] = 0

    resolved_target_score_mode = resolve_target_score_mode(
        target_crop_rgb,
        target_crop_mask,
        args.target_score_mode,
    )

    scale = np.sqrt(source_area / int(target_crop_mask.sum()))
    new_width = max(1, int(round(target_crop_mask.shape[1] * scale)))
    new_height = max(1, int(round(target_crop_mask.shape[0] * scale)))

    resize_interpolation = (
        cv2.INTER_NEAREST if resolved_target_score_mode == "pixel" else cv2.INTER_LINEAR
    )
    resized_target_rgb = cv2.resize(
        target_crop_rgb, (new_width, new_height), interpolation=resize_interpolation
    )
    resized_target_mask = cv2.resize(
        target_crop_mask, (new_width, new_height), interpolation=cv2.INTER_NEAREST
    )
    resized_target_rgb, resized_target_mask = pad_canvas_for_area(
        resized_target_rgb,
        resized_target_mask,
        source_area,
    )
    resized_target_mask = force_mask_area(resized_target_mask, source_area)

    source_pixels_rgb = source_rgb[source_mask > 0]
    score = build_target_score(
        resized_target_rgb,
        resized_target_mask,
        resolved_target_score_mode,
    )
    synthetic_rgb = reconstruct(source_pixels_rgb, resized_target_mask, score)
    source_foreground_rgba = make_rgba(source_rgb, source_mask)
    synthetic_rgba = make_rgba(synthetic_rgb, resized_target_mask)

    write_mask(intermediate_dir / "source_mask.png", source_mask)
    write_mask(intermediate_dir / "target_mask.png", target_mask)
    write_mask(intermediate_dir / "resized_target_mask.png", resized_target_mask)
    write_score_map(intermediate_dir / "target_score_map.png", score, resized_target_mask)
    write_rgb_reference(
        intermediate_dir / "target_resized_reference.png",
        resized_target_rgb,
        resized_target_mask,
    )

    Image.fromarray(source_foreground_rgba).save(
        output_dir / "source_foreground_transparent.png"
    )
    Image.fromarray(synthetic_rgba).save(output_dir / "synthetic_target_transparent.png")
    write_stats(
        output_dir / "foreground_stats_source_vs_synthetic.csv",
        foreground_stats(source_foreground_rgba, synthetic_rgba),
    )

    config = RunConfig(
        source=str(source_path),
        target=str(target_path),
        source_mask=None if args.source_uses_background else source_mask_requested,
        source_uses_background=bool(args.source_uses_background),
        source_mask_ignored=bool(args.source_uses_background and source_mask_requested),
        target_mask=None if args.target_uses_background else target_mask_requested,
        target_uses_background=bool(args.target_uses_background),
        target_mask_ignored=bool(args.target_uses_background and target_mask_requested),
        target_score_mode=str(args.target_score_mode),
        resolved_target_score_mode=resolved_target_score_mode,
        keep_all_components=bool(args.keep_all_components),
        source_threshold=float(args.source_threshold),
        target_threshold=float(args.target_threshold),
        mask_threshold=int(args.mask_threshold),
        crop_margin=int(args.crop_margin),
        intermediate_dir=str(intermediate_dir),
        output_dir=str(output_dir),
    )
    with (output_dir / "run_metadata.json").open("w", encoding="utf-8") as file:
        json.dump(asdict(config), file, indent=2)

    print(f"Wrote intermediate files to {intermediate_dir}")
    print(f"Wrote outputs to {output_dir}")


def main() -> None:
    run(parse_args())


if __name__ == "__main__":
    main()
