$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program exited with code $LASTEXITCODE" }
}
Invoke-Checked 'python' @('-m','pip','install','-r','requirements-build.txt')
Invoke-Checked 'python' @('-m','unittest','discover','-s','tests','-v')
Invoke-Checked 'python' @('-m','PyInstaller','--noconfirm','--clean','--onefile','--windowed','--name','MigrationTool','windows_gui.py')
Invoke-Checked 'python' @('-m','PyInstaller','--noconfirm','--clean','--onefile','--console','--name','MigrationTool-cli','windows_cli.py')
Invoke-Checked (Join-Path (Get-Location) 'dist/MigrationTool-cli.exe') @('--help')
$smoke = Join-Path ([System.IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $smoke | Out-Null
try {
    '[{"id":"demo","title":"Synthetic fixture","messages":[]}]' | Set-Content -Encoding utf8 (Join-Path $smoke 'export.json')
    $cli = Join-Path (Get-Location) 'dist/MigrationTool-cli.exe'
    $archive = Join-Path $smoke 'backup.zip'
    Invoke-Checked $cli @('backup',$archive,'--export',(Join-Path $smoke 'export.json'))
    Invoke-Checked $cli @('verify',$archive)
    Invoke-Checked $cli @('restore',$archive,(Join-Path $smoke 'restored'))
    if (-not (Test-Path (Join-Path $smoke 'restored/manifest.json'))) { throw 'Restoration smoke test failed' }
} finally {
    Remove-Item -LiteralPath $smoke -Recurse -Force
}
Get-ChildItem dist -Filter 'MigrationTool*.exe' | Sort-Object Name | ForEach-Object {
    "$((Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant())  $($_.Name)"
} | Set-Content -Encoding ascii dist/SHA256SUMS.txt
