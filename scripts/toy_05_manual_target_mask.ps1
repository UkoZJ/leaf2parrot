$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Args = @(
    "--source", (Join-Path $Root "data\01_raw\input_leaf.jpg"),
    "--target", (Join-Path $Root "data\01_raw\input_target_parrot.png"),
    "--target-mask", (Join-Path $Root "data\01_raw\toy_masks\target_mask_manual.png")
)
& (Join-Path $PSScriptRoot "run_single_toy.ps1") -ToyName "05_manual_target_mask" -ToyArgs $Args
