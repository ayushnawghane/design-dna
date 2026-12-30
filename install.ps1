# Copies the skill to where each tool looks for it.
#   .\install.ps1                  install for every tool whose config folder exists
#   .\install.ps1 -Tools claude    install for the named tools: claude, codex, gemini
# Run it again after editing anything in this folder. It replaces only this skill's files.
param(
    [ValidateSet('claude', 'codex', 'gemini')][string[]]$Tools,
    [string]$HomeDir = $env:USERPROFILE
)
$ErrorActionPreference = 'Stop'

$map = [ordered]@{
    claude = @{ Root = '.claude'; Skills = '.claude\skills' }
    codex  = @{ Root = '.codex';  Skills = '.agents\skills' }
    gemini = @{ Root = '.gemini'; Skills = '.agents\skills' }
}
if (-not $Tools) {
    $Tools = @($map.Keys | Where-Object { Test-Path (Join-Path $HomeDir $map[$_].Root) })
}
if (-not $Tools) { Write-Host 'No supported tool found. Name one with -Tools.'; return }

$source = Join-Path $PSScriptRoot 'skills\design-dna'
foreach ($tool in $Tools) {
    $target = Join-Path $HomeDir (Join-Path $map[$tool].Skills 'design-dna')
    foreach ($part in '', 'scripts', 'references') {
        New-Item -ItemType Directory -Force (Join-Path $target $part) | Out-Null
        Get-ChildItem (Join-Path $source $part) -File | Copy-Item -Destination (Join-Path $target $part) -Force
    }
    Write-Host "$tool : $target"
}

if (Get-Command python -ErrorAction SilentlyContinue) {
    python -c "import PIL, numpy, pymupdf" 2>$null
    if ($LASTEXITCODE -ne 0) { Write-Host 'Python packages are missing. Run: python -m pip install pillow numpy pymupdf' }
} else { Write-Host 'Python 3 is needed for images and PDFs.' }
if (-not (Get-Command node -ErrorAction SilentlyContinue) -and -not (Get-Command bun -ErrorAction SilentlyContinue)) {
    Write-Host 'Node 22+ or Bun is needed for websites and code.'
}
Write-Host 'Done. Start a new session to use it. If it helps you, a star helps others find it: https://github.com/ayushnawghane/design-dna'
