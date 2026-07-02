$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Args = @(
    "--source", (Join-Path $Root "data\01_raw\input_leaf.jpg"),
    "--target", (Join-Path $Root "data\01_raw\input_target_parrot.png")
)
& (Join-Path $PSScriptRoot "run_single_toy.ps1") -ToyName "01_default_auto" -ToyArgs $Args
