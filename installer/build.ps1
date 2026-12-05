# Compila dist\VozIsla-Setup-<versión>.exe
# Requisitos: Inno Setup 6 (winget install JRSoftware.InnoSetup --version 6.7.3 --scope user)
# Uso: pwsh -File installer\build.ps1
$ErrorActionPreference = "Stop"

# uv empaquetado en el instalador: versión fijada y verificada por SHA256
$UvVersion = "0.13.9"
$UvSha256 = "edd61f7f5728a56cc62455386661860bdfc7bab65872f39b0c25bdcc1d8e1beb"

$root = Split-Path $PSScriptRoot -Parent
$version = (Select-String -Path (Join-Path $root "pyproject.toml") -Pattern '^version = "(.+)"').Matches[0].Groups[1].Value
$build = Join-Path $PSScriptRoot "build"
New-Item -ItemType Directory -Force $build | Out-Null

$uvExe = Join-Path $build "uv.exe"
$stamp = Join-Path $build "uv.version"
if (-not (Test-Path $uvExe) -or -not (Test-Path $stamp) -or (Get-Content $stamp) -ne $UvVersion) {
    $zip = Join-Path $build "uv.zip"
    $url = "https://github.com/astral-sh/uv/releases/download/$UvVersion/uv-x86_64-pc-windows-msvc.zip"
    Write-Host "Descargando uv $UvVersion…"
    Invoke-WebRequest $url -OutFile $zip
    $hash = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($hash -ne $UvSha256) { throw "SHA256 de uv no coincide: $hash" }
    $tmp = Join-Path $build "uv-zip"
    Expand-Archive $zip -DestinationPath $tmp -Force
    Copy-Item (Join-Path $tmp "uv.exe") $uvExe -Force
    Remove-Item $tmp, $zip -Recurse -Force
    Invoke-WebRequest "https://raw.githubusercontent.com/astral-sh/uv/$UvVersion/LICENSE-MIT" -OutFile (Join-Path $build "uv-LICENSE-MIT")
    Set-Content $stamp $UvVersion
}

$iscc = @(
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
    (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe")
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "No se encontró ISCC.exe (Inno Setup 6)" }

& $iscc "/Qp" "/DAppVersion=$version" (Join-Path $PSScriptRoot "vozisla.iss")
if ($LASTEXITCODE -ne 0) { throw "ISCC falló ($LASTEXITCODE)" }

$setup = Join-Path $root "dist\VozIsla-Setup-$version.exe"
$sha = (Get-FileHash $setup -Algorithm SHA256).Hash.ToLowerInvariant()
"$sha  VozIsla-Setup-$version.exe" | Set-Content "$setup.sha256" -Encoding ascii
Write-Host "Instalador: $setup"
Write-Host "SHA256: $sha"
