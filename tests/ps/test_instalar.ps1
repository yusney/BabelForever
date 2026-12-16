# instalar.ps1 tests (Windows S5) against the built release folder, with throw-away APPDATA,
# LOCALAPPDATA and game folders. Run on Windows after packaging\windows\build.ps1:
#   powershell -ExecutionPolicy Bypass -File tests\ps\test_instalar.ps1 [-Release dist\BabelForever-windows]
param([string]$Release = "dist\BabelForever-windows")
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8  # the program prints UTF-8 when piped
$Release = (Resolve-Path $Release).ProviderPath
$Scratch = Join-Path ([System.IO.Path]::GetTempPath()) ("bf-test-" + [guid]::NewGuid())
$script:failures = 0
$script:total = 0

function Check([string]$name, [bool]$ok) {
    $script:total++
    if ($ok) { Write-Host "ok   $name" } else { Write-Host "FAIL $name"; $script:failures++ }
}

function Install([string[]]$arguments, [string]$from = $Release) {
    $out = & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $from "instalar.ps1") -SinPausa @arguments 2>&1 | Out-String
    return @{ Code = $LASTEXITCODE; Out = $out }
}

New-Item -ItemType Directory -Path $Scratch | Out-Null
try {
    $env:APPDATA = Join-Path $Scratch "roaming"
    $env:LOCALAPPDATA = Join-Path $Scratch "local"
    $Game = Join-Path $Scratch "games\World of Warcraft\_forever_"
    New-Item -ItemType Directory -Force -Path (Join-Path $Game "Interface\AddOns") | Out-Null
    $env:BABELFOREVER_BUSCAR_EN = Join-Path $Scratch "games"
    $Addon = Join-Path $Game "Interface\AddOns\BabelForever"
    $Config = Join-Path $env:APPDATA "babelforever\config.toml"
    $Program = Join-Path $env:LOCALAPPDATA "BabelForever"

    # 1. Fresh install, game found by searching.
    $r = Install @()
    Check "fresh install exits 0" ($r.Code -eq 0)
    Check "game found by searching" ($r.Out -like "*$Game*")
    Check "addon copied" (Test-Path (Join-Path $Addon "BabelForever.toc"))
    Check "window exe installed" (Test-Path (Join-Path $Program "BabelForever.exe"))
    Check "console exe installed" (Test-Path (Join-Path $Program "babelforever-consola.exe"))
    Check "Start menu shortcut" (Test-Path (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\BabelForever.lnk"))
    Check "config created" (Test-Path $Config)
    $record = [System.IO.File]::ReadAllBytes((Join-Path $env:APPDATA "babelforever\juego"))
    Check "game recorded without BOM" ($record[0] -ne 0xEF -and ([System.Text.Encoding]::UTF8.GetString($record).Trim() -eq $Game))
    Check "no autostart without -Inicio" (-not (Test-Path (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup\BabelForever.lnk")))

    # 2. The installed program sees the addon.
    $diag = & (Join-Path $Program "babelforever-consola.exe") diagnostico 2>&1 | Out-String
    Check "diagnostico finds the addon" ($diag -match "✓ Addon en el juego: versión")
    Check "diagnostico shows Windows checks" ($diag -match "Sistema: Windows")

    # 3. Reinstall: config untouched, stale addon files removed, -Inicio adds the startup shortcut.
    Add-Content -Path $Config -Value "# marca del usuario"
    New-Item -ItemType File -Path (Join-Path $Addon "viejo.lua") | Out-Null
    $r = Install @("-Juego", $Game, "-Inicio")
    Check "reinstall exits 0" ($r.Code -eq 0)
    Check "existing config untouched" ((Get-Content -Raw $Config) -like "*# marca del usuario*")
    Check "stale addon file removed" (-not (Test-Path (Join-Path $Addon "viejo.lua")))
    Check "autostart shortcut with -Inicio" (Test-Path (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup\BabelForever.lnk"))

    # 4. Errors.
    $notGame = Join-Path $Scratch "cualquiera"
    New-Item -ItemType Directory -Path $notGame | Out-Null
    $r = Install @("-Juego", $notGame)
    Check "not a game folder fails" ($r.Code -eq 1 -and $r.Out -like "*no parece la carpeta del juego*")
    Check "not a game folder left untouched" (-not (Test-Path (Join-Path $notGame "Interface")))
    $r = Install @("-Juego", (Join-Path $Scratch "no-existe"))
    Check "missing folder fails" ($r.Code -eq 1 -and $r.Out -like "*no existe la carpeta*")
    New-Item -ItemType Directory -Force -Path (Join-Path $Scratch "games\otro\World of Warcraft\_forever_") | Out-Null
    $r = Install @()
    Check "two games ask for -Juego" ($r.Code -eq 1 -and $r.Out -like "*varias carpetas*")
    $env:BABELFOREVER_BUSCAR_EN = Join-Path $Scratch "vacio"
    $r = Install @()
    Check "no game found explains -Juego" ($r.Code -eq 1 -and $r.Out -like "*-Juego*")
    $partial = Join-Path $Scratch "incompleto"
    New-Item -ItemType Directory -Path $partial | Out-Null
    Copy-Item (Join-Path $Release "instalar.ps1") $partial
    $r = Install @("-Juego", $Game) $partial
    Check "incomplete download explained" ($r.Code -eq 1 -and $r.Out -like "*Descomprime todo*")
    # Verifier F10: a linked addon folder is replaced without touching what it points to.
    $env:BABELFOREVER_BUSCAR_EN = Join-Path $Scratch "games"
    Remove-Item -Recurse -Force (Join-Path $Scratch "games\otro")
    $dev = Join-Path $Scratch "dev-addon"
    New-Item -ItemType Directory -Path $dev | Out-Null
    New-Item -ItemType File -Path (Join-Path $dev "sentinela.lua") | Out-Null
    Remove-Item -Recurse -Force $Addon
    New-Item -ItemType Junction -Path $Addon -Target $dev | Out-Null
    $r = Install @("-Juego", $Game)
    Check "linked addon: install exits 0" ($r.Code -eq 0)
    Check "linked addon: target folder untouched" (Test-Path (Join-Path $dev "sentinela.lua"))
    Check "linked addon: real addon installed" ((Test-Path (Join-Path $Addon "BabelForever.toc")) -and
        -not ((Get-Item $Addon -Force).Attributes -band [System.IO.FileAttributes]::ReparsePoint))

    # Verifier F2: an unexpected error gives a readable message and exit 1.
    $broken = Join-Path $Scratch "roto\World of Warcraft\_forever_"
    New-Item -ItemType Directory -Force -Path (Join-Path $broken "Interface") | Out-Null
    New-Item -ItemType File -Path (Join-Path $broken "Interface\AddOns") | Out-Null  # a file where a folder must go
    $r = Install @("-Juego", $broken)
    Check "unexpected error explained" ($r.Code -eq 1 -and $r.Out -like "*Error:*administrador*")

    $r = Install @("-Ayuda")
    Check "help exits 0" ($r.Code -eq 0 -and $r.Out -like "*-Inicio*")
} finally {
    Remove-Item -Recurse -Force $Scratch -ErrorAction SilentlyContinue
}
Write-Host "$($script:total - $script:failures)/$($script:total) installer checks passed"
if ($script:failures -gt 0) { exit 1 }
