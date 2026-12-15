# BabelForever installer for Windows (Windows S5).
# Copies the addon into the game, installs the program for this user, creates the Start menu shortcut
# and the config file. Run it from the unzipped BabelForever-windows folder:
#   powershell -ExecutionPolicy Bypass -File instalar.ps1 [-Juego <carpeta _forever_>] [-Inicio]
# This file is saved as UTF-8 with BOM so Windows PowerShell 5.1 reads the Spanish text correctly.
param(
    [string]$Juego = "",
    [switch]$Inicio,
    [switch]$Ayuda,
    [switch]$SinPausa  # tests and scripts: do not wait for Enter at the end
)
$ErrorActionPreference = "Stop"

function Say([string]$text) { Write-Host $text }
# "Run with PowerShell" closes the window at the end: wait so the user can read the result.
function Finish([int]$code) {
    if (-not $SinPausa) { Read-Host "Pulsa Enter para cerrar" | Out-Null }
    exit $code
}
function Fail([string]$text) { Write-Host "Error: $text" -ForegroundColor Red; Finish 1 }

if ($Ayuda) {
    Say "Uso: powershell -ExecutionPolicy Bypass -File instalar.ps1 [-Juego <carpeta _forever_>] [-Inicio]"
    Say "  -Juego   carpeta del juego, la que termina en _forever_ (si no la encuentro sola)"
    Say "  -Inicio  abre BabelForever solo al iniciar sesión en Windows"
    exit 0
}

$Root = $PSScriptRoot
$Program = Join-Path $env:LOCALAPPDATA "BabelForever"
$ConfigDir = Join-Path $env:APPDATA "babelforever"
$StartMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
$Startup = Join-Path $StartMenu "Startup"

Say "== BabelForever: instalación =="
# Any unexpected error (no permission in Program Files, a locked file...) ends here with a readable message.
try {

    # 1. Files of the download.
    $WindowExe = Join-Path $Root "BabelForever.exe"
    $ConsoleExe = Join-Path $Root "babelforever-consola.exe"
    $Addon = Join-Path $Root "addon\BabelForever"
    foreach ($path in @($WindowExe, $ConsoleExe, $Addon)) {
        if (-not (Test-Path $path)) {
            Fail "falta $path. Descomprime todo BabelForever-windows.zip y ejecuta instalar.ps1 desde esa carpeta."
        }
    }
    if (Get-Process -Name "BabelForever" -ErrorAction SilentlyContinue) {
        Fail "BabelForever está abierto. Ciérralo y vuelve a ejecutar instalar.ps1."
    }

    # 2. Game folder: the one that ends in _forever_.
    function Test-Game([string]$dir) {
        (Test-Path -LiteralPath $dir -PathType Container) -and
            ((Split-Path -Leaf $dir) -eq "_forever_" -or (Test-Path -LiteralPath (Join-Path $dir "Interface")))
    }

    if (-not $Juego) {
        Say "Buscando la carpeta del juego..."
        if ($env:BABELFOREVER_BUSCAR_EN) {
            $roots = $env:BABELFOREVER_BUSCAR_EN -split ";" | Where-Object { $_ }
        } else {
            $roots = @(${env:ProgramFiles(x86)}, $env:ProgramFiles) +
                (Get-PSDrive -PSProvider FileSystem | ForEach-Object { $_.Root })
            foreach ($key in @("HKLM:\SOFTWARE\WOW6432Node\Blizzard Entertainment\World of Warcraft",
                               "HKLM:\SOFTWARE\Blizzard Entertainment\World of Warcraft")) {
                $install = (Get-ItemProperty -Path $key -ErrorAction SilentlyContinue).InstallPath
                $parent = if ($install) { Split-Path -Parent $install.TrimEnd("\") } else { "" }
                if ($parent) { $roots += Split-Path -Parent $parent }  # ...\World of Warcraft\_retail_ -> the folder holding World of Warcraft
            }
        }
        $found = @()
        foreach ($root in ($roots | Where-Object { $_ } | Select-Object -Unique)) {
            if (-not (Test-Path -LiteralPath $root -PathType Container)) { continue }
            $found += Get-ChildItem -LiteralPath $root -Directory -Recurse -Depth 3 -Filter "_forever_" `
                    -ErrorAction SilentlyContinue |
                Where-Object { $_.FullName -like "*World of Warcraft*" } |
                ForEach-Object { $_.FullName.TrimEnd("\") }
        }
        # The same folder can be reached from two roots: keep each one once (Windows paths ignore case).
        $found = @($found | Sort-Object -Unique | Group-Object { $_.ToLowerInvariant() } | ForEach-Object { $_.Group[0] })
        if ($found.Count -eq 0) {
            Fail "no encuentro la carpeta del juego. Dímela así: instalar.ps1 -Juego `"C:\ruta\World of Warcraft\_forever_`""
        }
        if ($found.Count -gt 1) {
            Say "Encontré varias carpetas del juego:"
            $found | ForEach-Object { Say "  $_" }
            Fail "elige una así: instalar.ps1 -Juego `"<carpeta>`""
        }
        $Juego = $found[0]
    }
    if (-not (Test-Path -LiteralPath $Juego -PathType Container)) { Fail "no existe la carpeta $Juego." }
    $Juego = (Resolve-Path -LiteralPath $Juego).ProviderPath.TrimEnd("\")
    if (-not (Test-Game $Juego)) { Fail "$Juego no parece la carpeta del juego (debe terminar en _forever_)." }
    Say "✓ Juego: $Juego"

    # 3. Addon: replace the whole folder so files removed in a new version do not stay behind.
    $AddOns = Join-Path $Juego "Interface\AddOns"
    New-Item -ItemType Directory -Force -Path $AddOns | Out-Null
    $Target = Join-Path $AddOns "BabelForever"
    if (Test-Path -LiteralPath $Target) {
        $item = Get-Item -LiteralPath $Target -Force
        if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
            # A link (e.g. to a developer's copy): remove only the link, never the folder it points to.
            [System.IO.Directory]::Delete($Target)
        } else {
            Remove-Item -LiteralPath $Target -Recurse -Force
        }
    }
    Copy-Item -LiteralPath $Addon -Destination $Target -Recurse
    Say "✓ Addon copiado en $Target"

    # 4. Program for this user and the Start menu shortcut.
    New-Item -ItemType Directory -Force -Path $Program, $ConfigDir, $StartMenu | Out-Null
    Copy-Item -LiteralPath $WindowExe, $ConsoleExe -Destination $Program -Force
    Get-ChildItem -LiteralPath $Program -Filter *.exe | Unblock-File  # downloaded files carry a "from the internet" mark
    $Shell = New-Object -ComObject WScript.Shell
    function New-Shortcut([string]$path) {
        $link = $Shell.CreateShortcut($path)
        $link.TargetPath = Join-Path $Program "BabelForever.exe"
        $link.WorkingDirectory = $Program
        $link.Description = "Traductor de chat para WoW Forever"
        $link.Save()
    }
    New-Shortcut (Join-Path $StartMenu "BabelForever.lnk")
    # The program reads this file to find the addon (babelforever-consola diagnostico). UTF-8 without BOM.
    [System.IO.File]::WriteAllText((Join-Path $ConfigDir "juego"), "$Juego`n", (New-Object System.Text.UTF8Encoding $false))
    Say "✓ Programa instalado en $Program y acceso directo en el menú Inicio."

    # 5. Config file: created once, never overwritten (it holds the API key).
    & (Join-Path $Program "babelforever-consola.exe") crear-config
    if ($LASTEXITCODE -ne 0) { Fail "no se pudo crear la configuración." }

    # 6. Optional: open with Windows.
    if ($Inicio) {
        New-Item -ItemType Directory -Force -Path $Startup | Out-Null
        New-Shortcut (Join-Path $Startup "BabelForever.lnk")
        Say "✓ BabelForever se abrirá solo al iniciar sesión."
    }

    $Consola = Join-Path $Program "babelforever-consola.exe"
    Say ""
    Say "Listo. Siguientes pasos:"
    Say "  1. Si no lo hiciste, pega tu clave de Groq en $ConfigDir\config.toml (línea key = `"...`")."
    Say "  2. Comprueba que todo está bien con: & `"$Consola`" diagnostico"
    Say "  3. Abre BabelForever desde el menú Inicio y entra al juego."
    Finish 0
} catch {
    Fail "$($_.Exception.Message) Si el juego está en Archivos de programa, abre PowerShell como administrador y vuelve a ejecutarlo."
}
