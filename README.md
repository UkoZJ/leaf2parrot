# leaf2parrot

A general image-to-shape reconstruction tool.

## Overview

`leaf2parrot` takes pixels from a source image and reorganizes them to reconstruct the silhouette of a target image. The source and target can be segmented automatically or controlled with manual masks, and the pipeline can adapt its scoring strategy to either natural-image targets or pixel-art / icon-like targets.

The main goal of the app is to preserve the visual material of the source image while remapping it into the structure of a different target object.

## Short tutorial

The clearest quick example is to keep the same source image and compare two different target styles:

- a pixel-art target reconstructed with `--target-score-mode pixel`
- a photographic target reconstructed with `--target-score-mode natural`

This side-by-side figure shows the source image and the two resulting outputs:

![Source image and two target-style outputs](data/03_outputs/tutorial/toy_07_vs_08_comparison.png)

To regenerate this tutorial asset:

```powershell
C:\Users\zivko.juznic\AppData\Local\miniforge3\Scripts\mamba.exe run -n leaf2parrot python scripts/build_readme_tutorial_assets.py
```

## Project layout

```text
src/
  leaf2target.py
data/
  01_raw/
    input_leaf.jpg
    input_target_parrot.png
  02_intermediate/
  03_outputs/
```

## Setup

```powershell
C:\Users\zivko.juznic\AppData\Local\miniforge3\Scripts\mamba.exe env create -f env.yaml
```

## Run

```powershell
C:\Users\zivko.juznic\AppData\Local\miniforge3\Scripts\mamba.exe run -n leaf2parrot python src/leaf2target.py
```

Equivalent explicit run:

```powershell
C:\Users\zivko.juznic\AppData\Local\miniforge3\Scripts\mamba.exe run -n leaf2parrot python src/leaf2target.py `
  --source data/01_raw/input_leaf.jpg `
  --target data/01_raw/input_target_parrot.png
```

By default the source and target foreground masks are detected automatically from
alpha transparency or border-estimated background color. The target is cropped to
its detected silhouette, resized so its foreground area exactly matches the
source pixel pool, and reconstructed using each selected source pixel once.

## Manual masks

Manual masks from tools such as GIMP can override automatic masking:

```powershell
C:\Users\zivko.juznic\AppData\Local\miniforge3\Scripts\mamba.exe run -n leaf2parrot python src/leaf2target.py `
  --source-mask data/01_raw/source_mask.png `
  --target-mask data/01_raw/target_mask.png
```

For mask images, transparent pixels are background when alpha is present;
otherwise black pixels are background and non-black pixels are foreground.

## Source background mode

Use the full source image, including its background pixels, as the reconstruction
pool:

```powershell
C:\Users\zivko.juznic\AppData\Local\miniforge3\Scripts\mamba.exe run -n leaf2parrot python src/leaf2target.py --source-uses-background
```

When this flag is set, `--source-mask` is ignored and the target silhouette is
rescaled to match the full source image area.

## Background mode

Use the target background only as scoring context while keeping the final output
transparent outside the detected target silhouette:

```powershell
C:\Users\zivko.juznic\AppData\Local\miniforge3\Scripts\mamba.exe run -n leaf2parrot python src/leaf2target.py --target-uses-background
```

When this flag is set, the output is still filled only inside the target
silhouette. `--target-mask` is ignored and automatic target masking is used.

## Target score mode

Choose how the target score map is built:

```powershell
C:\Users\zivko.juznic\AppData\Local\miniforge3\Scripts\mamba.exe run -n leaf2parrot python src/leaf2target.py --target-score-mode auto
C:\Users\zivko.juznic\AppData\Local\miniforge3\Scripts\mamba.exe run -n leaf2parrot python src/leaf2target.py --target-score-mode natural
C:\Users\zivko.juznic\AppData\Local\miniforge3\Scripts\mamba.exe run -n leaf2parrot python src/leaf2target.py --target-score-mode pixel
```

Mode behavior:

- `auto`: detects whether the target behaves more like a natural image or a pixel-like icon.
- `natural`: uses the original multiscale gradient and contrast-driven score.
- `pixel`: uses hard color transitions, boundary emphasis, and palette rarity, and preserves the target structure with nearest-neighbor resizing.

## Outputs

Intermediate diagnostics are written to `data/02_intermediate/`:

- `source_mask.png`
- `target_mask.png`
- `resized_target_mask.png`
- `target_score_map.png`
- `target_resized_reference.png`

Final artifacts are written to `data/03_outputs/`:

- `source_foreground_transparent.png`
- `synthetic_target_transparent.png`
- `foreground_stats_source_vs_synthetic.csv`
- `run_metadata.json`

## Toy scripts

The [scripts](C:/Users/zivko.juznic/Dev/other/leaf2parrot/scripts) folder contains a small set of focused toy examples. Each toy writes to its own subfolder under `data/02_intermediate/toys/` and `data/03_outputs/toys/`, so you can compare behaviors side by side.

Run the full suite:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_all_toys.ps1
```

Run one example:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\toy_02_background_context.ps1
```

The scripts automatically rebuild manual toy masks in `data/01_raw/toy_masks/` before each run. Those masks are derived from the current raw inputs and are used only for the manual-mask toys.

Toy overview:

- `toy_01_default_auto.ps1`: automatic source mask + automatic target mask.
- `toy_02_background_context.ps1`: target background is used only as score-map context, while output transparency still follows the target silhouette.
- `toy_03_source_background_pool.ps1`: includes all source pixels, including the white source background, in the reconstruction pool.
- `toy_04_manual_source_mask.ps1`: manual source mask with automatic target mask.
- `toy_05_manual_target_mask.ps1`: automatic source mask with manual target mask.
- `toy_06_pixel_target_natural_mode.ps1`: forces `--target-score-mode natural` on the pixel-art target.
- `toy_07_pixel_target_pixel_mode.ps1`: forces `--target-score-mode pixel` on the pixel-art target. Compare this directly with toy 06 to see the score-mode effect on the same target.
- `toy_08_photo_target_natural_mode.ps1`: uses the attached parrot photo target with `--target-score-mode natural`.
