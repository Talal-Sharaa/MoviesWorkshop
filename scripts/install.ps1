[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot

function Find-Python {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        return @('py', '-3')
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        return @('python')
    }
    $Candidates = Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python*\python.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending
    if ($Candidates) {
        return @($Candidates[0].FullName)
    }
    return $null
}

$Python = @(Find-Python)
if (-not $Python) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw 'Python is missing and winget is unavailable. Install Python 3.10+ and rerun this script.'
    }
    Write-Host 'Python 3.12 was not found; installing it with winget...'
    & winget install --id Python.Python.3.12 --exact --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw "winget failed with exit code $LASTEXITCODE." }
    $Python = @(Find-Python)
    if (-not $Python) { throw 'Python was installed but is not visible. Open a new terminal and rerun this script.' }
}

$PythonExe = $Python[0]
$PythonPrefix = if ($Python.Count -gt 1) { $Python[1..($Python.Count - 1)] } else { @() }

& $PythonExe @PythonPrefix -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'
if ($LASTEXITCODE -ne 0) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw 'Python 3.10+ is required and winget is unavailable for an automatic upgrade.'
    }
    Write-Host 'The detected Python is too old; installing Python 3.12 with winget...'
    & winget install --id Python.Python.3.12 --exact --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw "winget failed with exit code $LASTEXITCODE." }
    $Python = @(Find-Python)
    $PythonExe = $Python[0]
    $PythonPrefix = if ($Python.Count -gt 1) { $Python[1..($Python.Count - 1)] } else { @() }
    & $PythonExe @PythonPrefix -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.10 or newer is still unavailable.' }
}

& $PythonExe @PythonPrefix -m venv (Join-Path $Root '.venv')
$VenvPython = Join-Path $Root '.venv\Scripts\python.exe'
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install $Root
& $VenvPython -m movies_workshop doctor --install

Write-Host "`nMoviesWorkshop is ready. Start it with: $Root\movies-workshop.ps1"
