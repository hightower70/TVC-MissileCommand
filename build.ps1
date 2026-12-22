# Build: assemble with SjASMPlus and wrap into a TVC .CAS file.
# Usage: .\build.ps1
$ErrorActionPreference = "Stop"
$root  = $PSScriptRoot
$src   = Join-Path $root "build\master.asm"
$build = Join-Path $root "build"
$bin   = Join-Path $build "main.bin"
$sym   = Join-Path $build "main.sym"
$lst   = Join-Path $build "main.lst"
$cas   = Join-Path $build "missile.cas"
$sjasm = Join-Path $root "bin\sjasmplus.exe"

if (-not (Test-Path $build)) { New-Item -ItemType Directory -Path $build | Out-Null }

Write-Host "Assembling $src ..."
& $sjasm "--raw=$bin" --nologo "--sym=$sym" "--lst=$lst" $src
if ($LASTEXITCODE -ne 0) { throw "sjasmplus failed ($LASTEXITCODE)" }

Write-Host "Packing CAS ..."
& python (Join-Path $root "tools\mkcas.py") $bin $cas
if ($LASTEXITCODE -ne 0) { throw "mkcas failed ($LASTEXITCODE)" }

Write-Host "OK -> $cas"
