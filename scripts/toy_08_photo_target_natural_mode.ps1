$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Args = @(
    "--source", (Join-Path $Root "data\01_raw\input_leaf.jpg"),
    "--target", (Join-Path $Root "data\01_raw\input_target_parrot_photo.png"),
    "--target-score-mode", "natural"
)
& (Join-Path $PSScriptRoot "run_single_toy.ps1") -ToyName "08_photo_target_natural_mode" -ToyArgs $Args
