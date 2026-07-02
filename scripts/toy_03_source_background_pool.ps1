$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Args = @(
    "--source", (Join-Path $Root "data\01_raw\input_leaf.jpg"),
    "--target", (Join-Path $Root "data\01_raw\input_target_parrot.png"),
    "--source-uses-background"
)
& (Join-Path $PSScriptRoot "run_single_toy.ps1") -ToyName "03_source_background_pool" -ToyArgs $Args
