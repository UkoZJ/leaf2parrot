$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Args = @(
    "--source", (Join-Path $Root "data\01_raw\input_leaf.jpg"),
    "--target", (Join-Path $Root "data\01_raw\input_target_parrot.png"),
    "--source-mask", (Join-Path $Root "data\01_raw\toy_masks\source_mask_manual.png")
)
& (Join-Path $PSScriptRoot "run_single_toy.ps1") -ToyName "04_manual_source_mask" -ToyArgs $Args
