$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Args = @(
    "--source", (Join-Path $Root "data\01_raw\input_leaf.jpg"),
    "--target", (Join-Path $Root "data\01_raw\input_target_parrot.png"),
    "--target-score-mode", "pixel"
)
& (Join-Path $PSScriptRoot "run_single_toy.ps1") -ToyName "07_pixel_target_pixel_mode" -ToyArgs $Args
