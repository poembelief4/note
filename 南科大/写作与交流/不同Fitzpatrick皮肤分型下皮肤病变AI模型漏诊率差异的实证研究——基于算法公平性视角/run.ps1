[CmdletBinding()]
param(
    [ValidateSet('All', 'Prepare', 'Train')]
    [string]$Stage = 'All',
    [string]$PythonExe,
    [string[]]$PackagePath
)

$ErrorActionPreference = 'Stop'
$project = $PSScriptRoot
$data = Join-Path $project 'data'

if (-not $PythonExe) {
    $localVenv = Join-Path $project '.venv\Scripts\python.exe'
    if (Test-Path -LiteralPath $localVenv) {
        $PythonExe = $localVenv
    } else {
        $localFile = Join-Path $project 'environment.local.psd1'
        if (Test-Path -LiteralPath $localFile) {
            $local = Import-PowerShellDataFile -LiteralPath $localFile
            $PythonExe = $local.PythonExe
            if (-not (Test-Path -LiteralPath $PythonExe)) {
                $poppler = Get-Command pdftoppm -ErrorAction SilentlyContinue
                if ($poppler) {
                    $runtime = $poppler.Source
                    for ($level = 0; $level -lt 5; $level++) { $runtime = Split-Path $runtime }
                    $PythonExe = Join-Path $runtime 'python\python.exe'
                }
            }
            if (-not $PackagePath) { $PackagePath = $local.PackagePath }
        } else {
            $PythonExe = (Get-Command python -ErrorAction Stop).Source
        }
    }
}
if (-not (Test-Path -LiteralPath $PythonExe -PathType Leaf)) {
    throw "Python not found at $PythonExe. Pass -PythonExe or create .venv."
}

$oldPythonPath = $env:PYTHONPATH
$oldBlasThreads = $env:OPENBLAS_NUM_THREADS
$oldPythonEncoding = $env:PYTHONIOENCODING

try {
    if ($PackagePath) {
        foreach ($directory in $PackagePath) {
            if (-not (Test-Path -LiteralPath $directory -PathType Container)) {
                throw "Missing Python package directory: $directory"
            }
        }
        $env:PYTHONPATH = $PackagePath -join [IO.Path]::PathSeparator
    }
    $env:OPENBLAS_NUM_THREADS = '1'
    $env:PYTHONIOENCODING = 'utf-8'
    $manifest = Join-Path $data 'manifest.csv'
    $images = Join-Path $data 'images'
    $prepared = (Test-Path -LiteralPath $manifest) -and (Test-Path -LiteralPath $images -PathType Container)
    if (($Stage -eq 'Prepare') -or ($Stage -eq 'All' -and -not $prepared)) {
        & $PythonExe -u (Join-Path $project 'scripts\prepare.py') 2>&1 |
            Tee-Object -FilePath (Join-Path $data 'prepare.log')
        if ($LASTEXITCODE -ne 0) { throw "Dataset preparation failed (exit $LASTEXITCODE)." }
    }
    if ($Stage -eq 'Prepare') { return }
    if (-not ((Test-Path -LiteralPath $manifest) -and (Test-Path -LiteralPath $images -PathType Container))) {
        throw 'Dataset is not prepared. Run the Prepare stage first.'
    }

    $runName = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
    $run = Join-Path (Join-Path $project 'runs') $runName
    New-Item -ItemType Directory -Path $run | Out-Null
    Write-Output "Run folder: $run"
    & $PythonExe -u (Join-Path $project 'scripts\train.py') --run-dir $run 2>&1 |
        Tee-Object -FilePath (Join-Path $run 'train.log')
    if ($LASTEXITCODE -ne 0) { throw "Training failed (exit $LASTEXITCODE). See $run\train.log" }

    & $PythonExe -u (Join-Path $project 'scripts\analyze.py') --run-dir $run 2>&1 |
        Tee-Object -FilePath (Join-Path $run 'analysis.log')
    if ($LASTEXITCODE -ne 0) { throw "Analysis failed (exit $LASTEXITCODE). See $run\analysis.log" }
    Write-Output "Completed run: $run"
} finally {
    $env:PYTHONPATH = $oldPythonPath
    $env:OPENBLAS_NUM_THREADS = $oldBlasThreads
    $env:PYTHONIOENCODING = $oldPythonEncoding
}

