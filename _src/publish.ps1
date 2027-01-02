# Rebuilds the studio site and pushes it to GitHub Pages (https://thanhpikachu-design.github.io/).
#   powershell -File StudioWebsite\_src\publish.ps1 "Update Room Sort Cat links"
#   powershell -File StudioWebsite\_src\publish.ps1 "New cover" -Only room-sort-cat
#   powershell -File StudioWebsite\_src\publish.ps1 "Text only" -NoRefresh
#   powershell -File StudioWebsite\_src\publish.ps1 "Take X off" -Drop x      only when the owner asked for it
param(
    [Parameter(Position = 0)][string]$Message = "Update studio site",
    [string[]]$Only = @(),
    [string[]]$Drop = @(),
    [switch]$NoRefresh
)
$ErrorActionPreference = "Stop"
$site = Split-Path -Parent $PSScriptRoot
Set-Location $site

$build = @("_src/build.py")
if (-not $NoRefresh) { $build += "--refresh"; $build += $Only }
$build += @("--check", "--links")
if ($Drop) { $build += "--drop"; $build += $Drop }
python @build
if ($LASTEXITCODE -eq 2) { throw "Games would vanish from the page, see [STOP] above. Nothing was pushed." }
if ($LASTEXITCODE -ne 0) { throw "A link or a picture is broken. Nothing was pushed." }

git add -A
git diff --cached --quiet
if ($LASTEXITCODE -eq 0) { Write-Host "Nothing changed, nothing to push."; exit 0 }
git commit -m $Message | Out-Null
git push origin main
if ($LASTEXITCODE -ne 0) { throw "git push failed" }

Write-Host "Pushed. Waiting for GitHub Pages..."
for ($i = 1; $i -le 12; $i++) {
    Start-Sleep -Seconds 20
    python _src/build.py --verify | Select-Object -Last 1
    if ($LASTEXITCODE -eq 0) { Write-Host "Live: https://thanhpikachu-design.github.io/"; exit 0 }
}
throw "The live site still differs from this folder after 4 minutes. Check the Pages build on GitHub."
