#Requires -Version 5.1
<#
.SYNOPSIS
  Actualiza la adaptacion local de copilot-goal-skill desde upstream (gsemet/copilot-goal-skill).

.DESCRIPTION
  Trabaja SIEMPRE sobre el layout del repo upstream (el README/docs/plugin viven
  con las mismas rutas relativas que en gsemet/copilot-goal-skill), por eso el
  patch aplicado aqui usa esas rutas. En svg153/skills este directorio completo
  vive en plugins\copilot-goal-skill\.

  Pasos:
  1. Clona el tag de upstream indicado (o el ultimo si no se pasa -Tag).
  2. Aplica el ultimo patch acumulado (patches\*.patch mas reciente) con git apply --3way.
  3. Sanitiza: aborta si quedan pines `model:` tras aplicar el patch.
  4. Copia el arbol completo (sin .git) a este directorio (plugins\copilot-goal-skill).
  5. Regenera el patch acumulado (upstream-nuevo -> adaptado) como patches\NNN-<tag>-nan-builders-models.patch.
  6. Actualiza UPSTREAM_VERSION.

  Si algo falla, NO toca la copia local: opera en temporal y solo copia al final.

.EXAMPLE
  .\tools\update-from-upstream.ps1 -Tag 1.3.0
  .\tools\update-from-upstream.ps1            # usa el ultimo tag del repo
#>
param(
    [string]$Tag = "",
    [string]$RepoUrl = "https://github.com/gsemet/copilot-goal-skill"
)

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$tmp = Join-Path $env:TEMP "goal-skill-update-$([guid]::NewGuid().ToString('N').Substring(0,8))"

# --- 0. Resolver tag -------------------------------------------------------
if (-not $Tag) {
    $Tag = (git ls-remote --tags --refs $RepoUrl |
        ForEach-Object { ($_ -split "`t")[1] -replace '^refs/tags/', '' } |
        Sort-Object { [version]($_ -replace '^v','') } | Select-Object -Last 1)
}
Write-Host ">> Tag a actualizar: $Tag" -ForegroundColor Cyan
$cur = ((Get-Content (Join-Path $root "UPSTREAM_VERSION")) -like 'tag:*') -replace 'tag:\s*',''
Write-Host ">> Version local: $cur" -ForegroundColor Cyan

# --- 1. Clone ---------------------------------------------------------------
git clone --depth 1 --branch $Tag $RepoUrl $tmp | Out-Null
$commit = (git -C $tmp rev-parse HEAD).Trim()
Write-Host ">> Clonado en $tmp ($commit)" -ForegroundColor Cyan

# --- 2. Aplicar ultimo patch -------------------------------------------------
$lastPatch = Get-ChildItem (Join-Path $root "patches") -Filter "*.patch" | Sort-Object Name | Select-Object -Last 1
if (-not $lastPatch) { throw "No hay patch en patches\. Ver UPSTREAM.md." }
Write-Host ">> Aplicando patch: $($lastPatch.Name)" -ForegroundColor Cyan
Push-Location $tmp
try {
    & git apply --3way $lastPatch.FullName 2>&1 | ForEach-Object { Write-Host $_ }
    if ($LASTEXITCODE -ne 0) {
        Write-Host "!! El patch NO aplica limpio sobre $Tag." -ForegroundColor Red
        Write-Host "!! Resuelve los conflictos en $tmp (re-aplica el patron), luego re-ejecuta con -SkipPatchApply si ya lo resolviste." -ForegroundColor Yellow
        Write-Host "!! Temporal conservado en: $tmp" -ForegroundColor Yellow
        Pop-Location; exit 1
    }
} finally { Pop-Location }

# --- 3. Sanitizar pines de modelo -------------------------------------------
$pins = Get-ChildItem $tmp -Recurse -File -Filter "*.md" |
    Where-Object { $_.FullName -notmatch '\\\.git\\' } |
    Select-String -Pattern '^\s*model\s*:\s*(GPT|Claude|Sonnet|Opus|Haiku|Gemini|o[134])'
if ($pins) {
    Write-Host "!! Quedan pines de modelo tras el patch:" -ForegroundColor Red
    $pins | ForEach-Object { Write-Host "   $($_.Filename):$($_.LineNumber): $($_.Line)" }
    Write-Host "!! Elimina o justifica cada pin en $tmp y vuelve a ejecutar." -ForegroundColor Yellow
    Pop-Location; exit 1
}
Write-Host ">> Sanitizacion OK: sin pines de modelo" -ForegroundColor Green

# --- 4. Copiar adaptacion al repo --------------------------------------------
Get-ChildItem $tmp -Force | Where-Object { $_.Name -ne '.git' } |
    ForEach-Object { Copy-Item $_.FullName $root -Recurse -Force }
Write-Host ">> Copia local actualizada a $Tag" -ForegroundColor Green
Remove-Item $tmp -Recurse -Force

# --- 5. Regenerar patch acumulado ---------------------------------------------
$regTmp = Join-Path $env:TEMP "goal-skill-patchgen-$([guid]::NewGuid().ToString('N').Substring(0,8))"
git clone --depth 1 --branch $Tag $RepoUrl $regTmp | Out-Null
# sobrescribir con la version adaptada recién copiada en $root
Get-ChildItem $root -Force | Where-Object { $_.Name -notin @('.git','patches','tools','UPSTREAM.md','UPSTREAM_VERSION') } |
    ForEach-Object { Copy-Item $_.FullName $regTmp -Recurse -Force }
Push-Location $regTmp
try {
    git add -A | Out-Null
    git diff --cached --stat
    $n = (Get-ChildItem (Join-Path $root "patches") -Filter "*.patch").Count + 1
    $newPatchName = "{0:d3}-{1}-nan-builders-models.patch" -f $n, ($Tag -replace '^v','')
    git diff --cached | Out-File -FilePath (Join-Path $root "patches\$newPatchName") -Encoding utf8
    Write-Host ">> Patch regenerado: patches\$newPatchName" -ForegroundColor Green
} finally { Pop-Location }
Remove-Item $regTmp -Recurse -Force

# --- 6. Actualizar UPSTREAM_VERSION ------------------------------------------
$uvPath = Join-Path $root "UPSTREAM_VERSION"
$c = Get-Content $uvPath
$c = $c -replace '^tag:.*',    "tag: $Tag"
$c = $c -replace '^commit:.*', "commit: $commit"
$c = $c -replace '^patch:.*',  "patch: patches/$newPatchName"
Set-Content $uvPath $c
Write-Host ">> UPSTREAM_VERSION actualizado. Revisa el diff en el repo y actualiza UPSTREAM.md si hiciste cambios manuales." -ForegroundColor Green
Write-Host ">> Fin OK." -ForegroundColor Green