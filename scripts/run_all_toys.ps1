$ToyScripts = @(
    "toy_01_default_auto.ps1",
    "toy_02_background_context.ps1",
    "toy_03_source_background_pool.ps1",
    "toy_04_manual_source_mask.ps1",
    "toy_05_manual_target_mask.ps1",
    "toy_06_pixel_target_natural_mode.ps1",
    "toy_07_pixel_target_pixel_mode.ps1",
    "toy_08_photo_target_natural_mode.ps1"
)

foreach ($ToyScript in $ToyScripts) {
    & (Join-Path $PSScriptRoot $ToyScript)
    if ($LASTEXITCODE -ne 0) {
        throw "Toy suite failed on $ToyScript"
    }
}

Write-Host "Finished all toy examples"
