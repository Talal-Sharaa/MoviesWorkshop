[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $MoviesWorkshopArgs
)

$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$VenvPython = Join-Path $Root '.venv\Scripts\python.exe'

if (Test-Path $VenvPython) {
    & $VenvPython -m movies_workshop @MoviesWorkshopArgs
    exit $LASTEXITCODE
}

$env:PYTHONPATH = if ($env:PYTHONPATH) {
    "$(Join-Path $Root 'src');$env:PYTHONPATH"
} else {
    Join-Path $Root 'src'
}

if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 -m movies_workshop @MoviesWorkshopArgs
    exit $LASTEXITCODE
}
if (Get-Command python -ErrorAction SilentlyContinue) {
    & python -m movies_workshop @MoviesWorkshopArgs
    exit $LASTEXITCODE
}

Write-Error 'Python 3.10+ was not found. Run .\scripts\install.ps1 first.'
