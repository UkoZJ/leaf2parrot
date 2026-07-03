from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATH = ROOT / "data" / "01_raw" / "input_leaf.jpg"
PIXEL_RESULT_PATH = (
    ROOT
    / "data"
    / "03_outputs"
    / "toys"
    / "07_pixel_target_pixel_mode"
    / "synthetic_target_transparent.png"
)
PHOTO_RESULT_PATH = (
    ROOT
    / "data"
    / "03_outputs"
    / "toys"
    / "08_photo_target_natural_mode"
    / "synthetic_target_transparent.png"
)
OUT_DIR = ROOT / "data" / "03_outputs" / "tutorial"
COMPARISON_PATH = OUT_DIR / "toy_07_vs_08_comparison.png"


def load_font() -> ImageFont.ImageFont:
    return ImageFont.load_default()


def fit_image(image: Image.Image, max_width: int, max_height: int) -> Image.Image:
    width, height = image.size
    scale = min(max_width / width, max_height / height)
    new_size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
    return image.resize(new_size, Image.Resampling.LANCZOS)


def make_card(image_path: Path, label: str, card_size: tuple[int, int]) -> Image.Image:
    font = load_font()
    card = Image.new("RGBA", card_size, (255, 255, 255, 255))
    draw = ImageDraw.Draw(card)
    draw.rounded_rectangle((0, 0, card_size[0] - 1, card_size[1] - 1), radius=8, outline=(210, 210, 210), width=1)

    image = Image.open(image_path).convert("RGBA")
    fitted = fit_image(image, card_size[0] - 24, card_size[1] - 56)
    x = (card_size[0] - fitted.width) // 2
    y = 14
    card.alpha_composite(fitted, (x, y))

    text_bbox = draw.textbbox((0, 0), label, font=font)
    text_width = text_bbox[2] - text_bbox[0]
    draw.text(((card_size[0] - text_width) // 2, card_size[1] - 28), label, fill=(40, 40, 40), font=font)
    return card


def build_comparison_figure() -> None:
    labels = [
        (SOURCE_PATH, "Source leaf"),
        (PIXEL_RESULT_PATH, "Pixel-art target result"),
        (PHOTO_RESULT_PATH, "Photo target result"),
    ]
    card_size = (320, 320)
    gap = 20
    padding = 20
    width = padding * 2 + len(labels) * card_size[0] + (len(labels) - 1) * gap
    height = 344

    figure = Image.new("RGBA", (width, height), (255, 255, 255, 255))

    for index, (path, label) in enumerate(labels):
        card = make_card(path, label, card_size)
        x = padding + index * (card_size[0] + gap)
        figure.alpha_composite(card, (x, 12))

    figure.save(COMPARISON_PATH)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_comparison_figure()
    print(f"Wrote {COMPARISON_PATH}")


if __name__ == "__main__":
    main()
