param(
    [Parameter(Mandatory = $true)]
    [string]$ToyName,

    [string[]]$ToyArgs = @()
)

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DefaultMamba = Join-Path $HOME "AppData\Local\miniforge3\Scripts\mamba.exe"

if (Test-Path $DefaultMamba) {
    $Mamba = $DefaultMamba
} else {
    $Mamba = (Get-Command mamba -ErrorAction Stop).Source
}

$IntermediateDir = Join-Path $Root ("data\02_intermediate\toys\" + $ToyName)
$OutputDir = Join-Path $Root ("data\03_outputs\toys\" + $ToyName)

New-Item -ItemType Directory -Force -Path $IntermediateDir, $OutputDir | Out-Null

& $Mamba run -n leaf2parrot python (Join-Path $Root "scripts\build_toy_masks.py")
if ($LASTEXITCODE -ne 0) {
    throw "Toy mask generation failed for $ToyName."
}

$CommandArgs = @(
    "run",
    "-n",
    "leaf2parrot",
    "python",
    (Join-Path $Root "src\leaf2target.py"),
    "--intermediate-dir",
    $IntermediateDir,
    "--output-dir",
    $OutputDir
) + $ToyArgs

& $Mamba @CommandArgs
if ($LASTEXITCODE -ne 0) {
    throw "Toy example failed: $ToyName"
}

Write-Host "Finished $ToyName"
